import json
from app.config import ANNOTATION_DIR
from app.database import get_connection


def export_coco():
    """Export annotated images in COCO JSON format."""

    with get_connection() as connection:
        images = connection.execute("""
            SELECT DISTINCT i.id, i.filename, i.stored_filename,
                   i.width, i.height
            FROM images i
            INNER JOIN annotations a ON a.image_id = i.id
            ORDER BY i.id
        """).fetchall()

        annotations = connection.execute("""
            SELECT a.*
            FROM annotations a
            INNER JOIN images i ON i.id = a.image_id
            ORDER BY a.id
        """).fetchall()

    labels = sorted({a["label"] for a in annotations})
    category_ids = {label: i + 1 for i, label in enumerate(labels)}

    coco_images = [
        {
            "id": img["id"],
            "file_name": img["stored_filename"] or img["filename"],
            "width": img["width"],
            "height": img["height"]
        }
        for img in images
    ]

    coco_annotations = []

    for a in annotations:
        x, y = a["x_min"], a["y_min"]
        width = a["x_max"] - x
        height = a["y_max"] - y

        if width <= 0 or height <= 0:
            continue

        coco_annotations.append({
            "id": a["id"],
            "image_id": a["image_id"],
            "category_id": category_ids[a["label"]],
            "bbox": [x, y, width, height],
            "area": width * height,
            "iscrowd": 0
        })

    coco_data = {
        "info": {
            "description": "VisionLab AI-Assisted Image Annotation Dataset",
            "version": "1.0"
        },
        "images": coco_images,
        "annotations": coco_annotations,
        "categories": [
            {
                "id": category_ids[label],
                "name": label,
                "supercategory": "object"
            }
            for label in labels
        ]
    }

    ANNOTATION_DIR.mkdir(parents=True, exist_ok=True)
    output_path = ANNOTATION_DIR / "visionlab_coco.json"

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(coco_data, f, indent=4)

    return output_path
