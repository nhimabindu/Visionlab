from pathlib import Path
from uuid import uuid4
from io import BytesIO

from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from PIL import Image, UnidentifiedImageError

from app.config import UPLOAD_DIR
from app.database import get_connection, create_tables
from app.detector import detect_objects
from app.annotations import save_annotation, get_annotations, delete_annotation
from app.coco_export import export_coco


app = FastAPI(
    title="VisionLab",
    description="AI-Assisted Image Annotation Platform",
    version="1.2.1"
)


# ---------------------------------------------------------------------
# REQUEST MODELS
# ---------------------------------------------------------------------

class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""


class ProjectUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""


class LabelCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    color: str = "#9875ff"


class LabelUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    color: str = "#9875ff"


class AnnotationRequest(BaseModel):
    label: str = Field(min_length=1, max_length=100)
    box: list[float]
    confidence: float | None = None
    source: str = "manual"
    label_id: int | None = None


class AssignImageRequest(BaseModel):
    project_id: int | None


class ImageCategoryRequest(BaseModel):
    category: str = Field(min_length=1, max_length=80)


# ---------------------------------------------------------------------
# STARTUP
# ---------------------------------------------------------------------

@app.on_event("startup")
def startup():
    create_tables()


# ---------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024


def _project_exists(project_id: int) -> bool:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id FROM projects WHERE id = ?",
            (project_id,)
        ).fetchone()
    return row is not None


def _image_row(image_id: int):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM images WHERE id = ?",
            (image_id,)
        ).fetchone()
    return row


def _allowed_image_roots():
    """Return the only directories from which stored images may be served/read."""
    project_root = Path(__file__).resolve().parent.parent
    return [
        Path(UPLOAD_DIR).resolve(),
        (project_root / "data" / "dataset" / "images").resolve(),
        (project_root / "new_high_quality_dataset").resolve(),
        (project_root / "new_high_quality_dataset").resolve()
    ]


def _is_allowed_image_path(image_path: Path) -> bool:
    image_path = image_path.resolve()
    return any(
        image_path == root or root in image_path.parents
        for root in _allowed_image_roots()
    )


def _validate_box(box):
    if len(box) != 4:
        raise HTTPException(
            status_code=400,
            detail="Bounding box must contain [x_min, y_min, x_max, y_max]."
        )

    x1, y1, x2, y2 = box
    if x1 < 0 or y1 < 0 or x2 <= x1 or y2 <= y1:
        raise HTTPException(
            status_code=400,
            detail="Invalid bounding box."
        )


# ---------------------------------------------------------------------
# HEALTH
# ---------------------------------------------------------------------

@app.get("/api/health")
def health():
    return {"status": "ok", "application": "VisionLab"}


# ---------------------------------------------------------------------
# PROJECT MANAGEMENT
# ---------------------------------------------------------------------

@app.post("/api/projects", status_code=201)
def create_project(project: ProjectCreateRequest):
    name = project.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Project name cannot be empty.")

    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO projects (name, description) VALUES (?, ?)",
            (name, project.description.strip())
        )
        row = connection.execute(
            "SELECT * FROM projects WHERE id = ?",
            (cursor.lastrowid,)
        ).fetchone()

    return {"message": "Project created successfully.", "project": dict(row)}


@app.get("/api/projects")
def get_projects():
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT p.*,
                   COUNT(DISTINCT i.id) AS image_count,
                   COUNT(DISTINCT a.id) AS annotation_count
            FROM projects p
            LEFT JOIN images i ON i.project_id = p.id
            LEFT JOIN annotations a ON a.image_id = i.id
            GROUP BY p.id
            ORDER BY p.id
            """
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/projects/{project_id}")
def get_project(project_id: int):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM projects WHERE id = ?",
            (project_id,)
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return dict(row)


@app.put("/api/projects/{project_id}")
def update_project(project_id: int, project: ProjectUpdateRequest):
    name = project.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Project name cannot be empty.")

    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE projects
            SET name = ?, description = ?
            WHERE id = ?
            """,
            (name, project.description.strip(), project_id)
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Project not found.")

        row = connection.execute(
            "SELECT * FROM projects WHERE id = ?",
            (project_id,)
        ).fetchone()

    return {"message": "Project updated successfully.", "project": dict(row)}


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: int):
    with get_connection() as connection:
        exists = connection.execute(
            "SELECT id FROM projects WHERE id = ?",
            (project_id,)
        ).fetchone()

        if exists is None:
            raise HTTPException(status_code=404, detail="Project not found.")

        # Preserve images and annotations when deleting a project.
        connection.execute(
            """
            UPDATE annotations
            SET label_id = NULL
            WHERE label_id IN (
                SELECT id FROM labels WHERE project_id = ?
            )
            """,
            (project_id,)
        )
        connection.execute(
            "UPDATE images SET project_id = NULL WHERE project_id = ?",
            (project_id,)
        )
        connection.execute(
            "DELETE FROM projects WHERE id = ?",
            (project_id,)
        )

    return {
        "message": "Project deleted. Existing images and annotations were preserved."
    }


# ---------------------------------------------------------------------
# LABEL MANAGEMENT
# ---------------------------------------------------------------------

@app.post("/api/projects/{project_id}/labels", status_code=201)
def create_label(project_id: int, label: LabelCreateRequest):
    name = label.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Label name cannot be empty.")
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found.")

    try:
        with get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO labels (project_id, name, color)
                VALUES (?, ?, ?)
                """,
                (project_id, name, label.color)
            )
            row = connection.execute(
                "SELECT * FROM labels WHERE id = ?",
                (cursor.lastrowid,)
            ).fetchone()
    except Exception as exc:
        if "UNIQUE" in str(exc).upper():
            raise HTTPException(
                status_code=409,
                detail="This label already exists in the project."
            )
        raise

    return {"message": "Label created successfully.", "label": dict(row)}


@app.get("/api/projects/{project_id}/labels")
def get_project_labels(project_id: int):
    if not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found.")

    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM labels WHERE project_id = ? ORDER BY id",
            (project_id,)
        ).fetchall()
    return [dict(row) for row in rows]


@app.put("/api/labels/{label_id}")
def update_label(label_id: int, label: LabelUpdateRequest):
    name = label.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Label name cannot be empty.")

    with get_connection() as connection:
        existing = connection.execute(
            "SELECT id FROM labels WHERE id = ?",
            (label_id,)
        ).fetchone()
        if existing is None:
            raise HTTPException(status_code=404, detail="Label not found.")

        try:
            connection.execute(
                "UPDATE labels SET name = ?, color = ? WHERE id = ?",
                (name, label.color, label_id)
            )
        except Exception as exc:
            if "UNIQUE" in str(exc).upper():
                raise HTTPException(
                    status_code=409,
                    detail="This label already exists in the project."
                )
            raise

        row = connection.execute(
            "SELECT * FROM labels WHERE id = ?",
            (label_id,)
        ).fetchone()

    return {"message": "Label updated successfully.", "label": dict(row)}


@app.delete("/api/labels/{label_id}")
def delete_label(label_id: int):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id FROM labels WHERE id = ?",
            (label_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Label not found.")

        connection.execute(
            "UPDATE annotations SET label_id = NULL WHERE label_id = ?",
            (label_id,)
        )
        connection.execute("DELETE FROM labels WHERE id = ?", (label_id,))

    return {"message": "Label deleted. Existing annotation text was preserved."}


# ---------------------------------------------------------------------
@app.get("/api/statistics")
def get_statistics():
    with get_connection() as connection:
        total_images = connection.execute(
            "SELECT COUNT(*) FROM images"
        ).fetchone()[0]

        total_annotations = connection.execute(
            "SELECT COUNT(*) FROM annotations"
        ).fetchone()[0]

    return {
        "total_images": total_images,
        "total_annotations": total_annotations
    }


# IMAGE UPLOAD AND LIBRARY
# ---------------------------------------------------------------------

@app.post("/api/images/upload", status_code=201)
async def upload_image(
    file: UploadFile = File(...),
    project_id: int | None = Form(default=None)
):
    if project_id is not None and not _project_exists(project_id):
        raise HTTPException(status_code=404, detail="Project not found.")

    original_name = Path(file.filename or "image").name
    extension = Path(original_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported image type. Use JPG, JPEG, PNG, or WEBP."
        )

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds the 20 MB upload limit.")

    try:
        with Image.open(BytesIO(content)) as image:
            image.verify()
        with Image.open(BytesIO(content)) as image:
            width, height = image.size
    except (UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is not a valid image."
        )

    stored_filename = f"{uuid4().hex}{extension}"
    destination = Path(UPLOAD_DIR) / stored_filename
    destination.write_bytes(content)

    try:
        with get_connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO images (
                    filename, stored_filename, file_path,
                    width, height, project_id
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    original_name,
                    stored_filename,
                    str(destination.resolve()),
                    width,
                    height,
                    project_id
                )
            )
            row = connection.execute(
                "SELECT * FROM images WHERE id = ?",
                (cursor.lastrowid,)
            ).fetchone()
    except Exception:
        destination.unlink(missing_ok=True)
        raise

    return {"message": "Image uploaded successfully.", "image": dict(row)}


@app.get("/api/images")
def get_images(project_id: int | None = None, category: str | None = None):
    clauses, params = [], []
    if project_id is not None:
        if not _project_exists(project_id):
            raise HTTPException(status_code=404, detail="Project not found.")
        clauses.append("project_id = ?")
        params.append(project_id)
    if category and category.strip().lower() not in {"all", ""}:
        clauses.append("LOWER(COALESCE(category, 'Unclassified')) = LOWER(?)")
        params.append(category.strip())
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    with get_connection() as connection:
        rows = connection.execute(
            f"SELECT * FROM images{where} ORDER BY uploaded_at DESC, id DESC", params
        ).fetchall()
    return [dict(row) for row in rows]


@app.get("/api/categories")
def get_categories():
    with get_connection() as connection:
        rows = connection.execute("""
            SELECT COALESCE(NULLIF(TRIM(category), ''), 'Unclassified') AS category,
                   COUNT(*) AS image_count
            FROM images GROUP BY category ORDER BY category COLLATE NOCASE
        """).fetchall()
    return [dict(row) for row in rows]


@app.put("/api/images/{image_id}/category")
def update_image_category(image_id: int, payload: ImageCategoryRequest):
    category = payload.category.strip()
    if not category:
        raise HTTPException(status_code=400, detail="Category cannot be empty.")
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE images SET category = ?, category_confidence = NULL, category_source = 'manual' WHERE id = ?",
            (category, image_id)
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Image not found.")
        row = connection.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone()
    return {"message": "Category updated.", "image": dict(row)}


@app.post("/api/images/{image_id}/classify")
def classify_image(image_id: int, categories: str = "Animals, People, Vehicles, Nature, Food, Buildings, Sports, Technology, Other"):
    row = _image_row(image_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    path = Path(row["file_path"]).resolve()
    if not _is_allowed_image_path(path) or not path.is_file():
        raise HTTPException(status_code=404, detail="Image file not found.")
    choices = list(dict.fromkeys(x.strip() for x in categories.split(",") if x.strip()))
    if len(choices) < 2 or len(choices) > 30:
        raise HTTPException(status_code=400, detail="Provide between 2 and 30 comma-separated categories.")
    try:
        from transformers import pipeline
        global _classification_pipeline
        try:
            classifier = _classification_pipeline
        except NameError:
            _classification_pipeline = None
            classifier = None
        if classifier is None:
            _classification_pipeline = pipeline("zero-shot-image-classification", model="openai/clip-vit-base-patch32", device=-1)
            classifier = _classification_pipeline
        with Image.open(path) as image:
            result = classifier(image.convert("RGB"), candidate_labels=choices)
        best = result[0]
        with get_connection() as connection:
            connection.execute(
                "UPDATE images SET category = ?, category_confidence = ?, category_source = 'ai' WHERE id = ?",
                (best["label"], float(best["score"]), image_id)
            )
            updated = connection.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone()
        return {"message": "Image classified.", "prediction": best, "image": dict(updated), "all_scores": result}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Image classification failed: {exc}")


@app.get("/api/images/{image_id}/file")
def get_image_file(image_id: int):
    row = _image_row(image_id)

    if row is None:
        raise HTTPException(status_code=404, detail="Image not found.")

    path = Path(row["file_path"]).resolve()

    if not _is_allowed_image_path(path) or not path.is_file():
        raise HTTPException(status_code=404, detail="Image file not found.")

    media_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }
    media_type = media_types.get(path.suffix.lower())

    if media_type is None:
        raise HTTPException(status_code=415, detail="Unsupported image format.")

    return FileResponse(
        path=path,
        media_type=media_type,
        headers={"Content-Disposition": "inline"},
    )


@app.put("/api/images/{image_id}/project")
def assign_image_to_project(
    image_id: int,
    assignment: AssignImageRequest
):
    if _image_row(image_id) is None:
        raise HTTPException(status_code=404, detail="Image not found.")

    if (
        assignment.project_id is not None
        and not _project_exists(assignment.project_id)
    ):
        raise HTTPException(status_code=404, detail="Project not found.")

    with get_connection() as connection:
        connection.execute(
            "UPDATE images SET project_id = ? WHERE id = ?",
            (assignment.project_id, image_id)
        )

    return {
        "message": "Image project assignment updated.",
        "image_id": image_id,
        "project_id": assignment.project_id
    }


# ---------------------------------------------------------------------
# AI DETECTION
# ---------------------------------------------------------------------

@app.post("/api/images/{image_id}/detect")
def detect_image_objects(image_id: int, prompt: str):
    row = _image_row(image_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Image not found.")

    image_path = Path(row["file_path"]).resolve()
    if not _is_allowed_image_path(image_path) or not image_path.is_file():
        raise HTTPException(status_code=404, detail="Image file not found.")

    try:
        with Image.open(image_path) as image:
            result = detect_objects(image.copy(), prompt)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Object detection failed: {exc}"
        )


# ---------------------------------------------------------------------
# ANNOTATION MANAGEMENT
# ---------------------------------------------------------------------

@app.get("/api/images/{image_id}/annotations")
def list_image_annotations(image_id: int):
    if _image_row(image_id) is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    return get_annotations(image_id)


@app.post("/api/images/{image_id}/annotations", status_code=201)
def create_annotation(
    image_id: int,
    annotation: AnnotationRequest
):
    image_row = _image_row(image_id)
    if image_row is None:
        raise HTTPException(status_code=404, detail="Image not found.")

    _validate_box(annotation.box)

    if annotation.source not in {"manual", "ai"}:
        raise HTTPException(
            status_code=400,
            detail="Source must be 'manual' or 'ai'."
        )

    if (
        annotation.confidence is not None
        and not 0 <= annotation.confidence <= 1
    ):
        raise HTTPException(
            status_code=400,
            detail="Confidence must be between 0 and 1."
        )

    label_text = annotation.label.strip()
    label_id = annotation.label_id

    if label_id is not None:
        with get_connection() as connection:
            label_row = connection.execute(
                """
                SELECT id, project_id, name
                FROM labels
                WHERE id = ?
                """,
                (label_id,)
            ).fetchone()

        if label_row is None:
            raise HTTPException(status_code=404, detail="Selected label not found.")
        if image_row["project_id"] != label_row["project_id"]:
            raise HTTPException(
                status_code=400,
                detail="The selected label does not belong to this image's project."
            )
        label_text = label_row["name"]

    x1, y1, x2, y2 = annotation.box
    try:
        annotation_id = save_annotation(
            image_id=image_id,
            label=label_text,
            x_min=x1,
            y_min=y1,
            x_max=x2,
            y_max=y2,
            confidence=annotation.confidence,
            source=annotation.source
        )

        if label_id is not None:
            with get_connection() as connection:
                connection.execute(
                    "UPDATE annotations SET label_id = ? WHERE id = ?",
                    (label_id, annotation_id)
                )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "message": "Annotation saved successfully.",
        "annotation_id": annotation_id
    }


@app.get("/api/annotations")
def list_all_annotations():
    """
    Return all saved annotations with their original image details.
    """

    with get_connection() as connection:
        rows = connection.execute("""
            SELECT
                a.id,
                a.image_id,
                a.label,
                a.x_min,
                a.y_min,
                a.x_max,
                a.y_max,
                a.confidence,
                a.source,
                a.created_at,
                a.label_id,
                i.filename AS image_filename,
                i.width AS image_width,
                i.height AS image_height,
                i.project_id
            FROM annotations AS a
            INNER JOIN images AS i
                ON a.image_id = i.id
            ORDER BY a.created_at DESC, a.id DESC
        """).fetchall()

    return [dict(row) for row in rows]


@app.get("/api/annotations/{annotation_id}")
def get_annotation(annotation_id: int):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM annotations WHERE id = ?",
            (annotation_id,)
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Annotation not found.")
    return dict(row)



@app.put("/api/annotations/{annotation_id}")
def update_annotation(
    annotation_id: int,
    annotation: AnnotationRequest
):
    with get_connection() as connection:
        existing = connection.execute(
            "SELECT * FROM annotations WHERE id = ?",
            (annotation_id,)
        ).fetchone()

        if existing is None:
            raise HTTPException(
                status_code=404,
                detail="Annotation not found."
            )

        image = connection.execute(
            "SELECT * FROM images WHERE id = ?",
            (existing["image_id"],)
        ).fetchone()

        if image is None:
            raise HTTPException(
                status_code=404,
                detail="Image not found."
            )

        _validate_box(annotation.box)

        if annotation.source not in {"manual", "ai"}:
            raise HTTPException(
                status_code=400,
                detail="Source must be 'manual' or 'ai'."
            )

        if (
            annotation.confidence is not None
            and not 0 <= annotation.confidence <= 1
        ):
            raise HTTPException(
                status_code=400,
                detail="Confidence must be between 0 and 1."
            )

        label_text = annotation.label.strip()

        if not label_text:
            raise HTTPException(
                status_code=400,
                detail="Annotation label cannot be empty."
            )

        label_id = annotation.label_id

        if label_id is not None:
            label_row = connection.execute(
                "SELECT id, project_id, name FROM labels WHERE id = ?",
                (label_id,)
            ).fetchone()

            if label_row is None:
                raise HTTPException(
                    status_code=404,
                    detail="Selected label not found."
                )

            if image["project_id"] != label_row["project_id"]:
                raise HTTPException(
                    status_code=400,
                    detail="Selected label does not belong to this image's project."
                )

            label_text = label_row["name"]

        elif label_text == existing["label"]:
            label_id = existing["label_id"]

        x1, y1, x2, y2 = annotation.box

        connection.execute(
            """
            UPDATE annotations
            SET label = ?,
                x_min = ?,
                y_min = ?,
                x_max = ?,
                y_max = ?,
                confidence = ?,
                source = ?,
                label_id = ?
            WHERE id = ?
            """,
            (
                label_text,
                x1, y1, x2, y2,
                annotation.confidence,
                annotation.source,
                label_id,
                annotation_id
            )
        )

        updated = connection.execute(
            "SELECT * FROM annotations WHERE id = ?",
            (annotation_id,)
        ).fetchone()

    return {
        "message": "Annotation updated successfully.",
        "annotation": dict(updated)
    }


@app.delete("/api/annotations/{annotation_id}")
def remove_annotation(annotation_id: int):
    if not delete_annotation(annotation_id):
        raise HTTPException(status_code=404, detail="Annotation not found.")
    return {"message": "Annotation deleted successfully."}


# ---------------------------------------------------------------------
# COCO EXPORT
# ---------------------------------------------------------------------

@app.get("/api/export/coco")
def download_coco_export():
    output_path = Path(export_coco())
    if not output_path.is_file():
        raise HTTPException(
            status_code=500,
            detail="COCO export could not be created."
        )

    return FileResponse(
        output_path,
        media_type="application/json",
        filename=output_path.name
    )


# ---------------------------------------------------------------------
# FRONTEND
# ---------------------------------------------------------------------

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@app.get("/")
def home():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.is_file():
        raise HTTPException(
            status_code=404,
            detail="Frontend index.html not found."
        )
    return FileResponse(index_file)


# Keep the static mount last so it does not shadow API routes.
if FRONTEND_DIR.is_dir():
    app.mount(
        "/",
        StaticFiles(directory=FRONTEND_DIR),
        name="frontend"
    )

# SERVE FRONTEND CSS AND JAVASCRIPT

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app.mount(
    "/",
    StaticFiles(directory=FRONTEND_DIR),
    name="frontend"
)
