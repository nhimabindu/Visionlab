



# VisionLab — AI-Assisted Image Annotation Platform

VisionLab is a web-based computer-vision workspace for managing image datasets, assigning image-level categories, generating AI-assisted object-detection proposals, creating and managing bounding-box annotations, and exporting annotation data in COCO JSON format.

## Project features

- Image dataset storage and browsing
- Image-level category assignment and manual category correction
- Prompt-based AI object detection
- Manual bounding-box annotation
- Annotation creation, retrieval, editing, and deletion
- SQLite persistence
- COCO JSON export
- Overview dashboard, Annotation Studio, Image Library, AI Analytics, and Export Center
- Saved Annotations page intended to display annotations across all images, with All / Manual / AI filters and search
- Open a saved annotation in Annotation Studio and select its bounding box

> **Saved Annotations status:** The per-image annotation API is verified for the test image described below. The global Saved Annotations page and its browser-side listing/filter workflow still require end-to-end verification.

## Technology stack

- Python
- FastAPI
- Uvicorn
- SQLite
- PyTorch
- Hugging Face Transformers
- HTML, CSS, and JavaScript
- COCO JSON

## Project structure

The main application is organized into a backend and frontend:

```text
visionlab/
├── app/
│   ├── api.py
│   ├── annotations.py
│   └── database.py
├── frontend/
│   ├── app.js
│   ├── index.html
│   └── style.css
└── data/
    ├── database/
    │   └── visionlab.db
    └── uploads/
```

The exact project may contain additional model, configuration, backup, and export files.

## Run the API

From the project root (the directory containing the `app` folder), start the FastAPI server:

```bash
python -m uvicorn app.api:app --host 0.0.0.0 --port 8000
```

In a Jupyter notebook, you can start it from a cell:

```python
import subprocess
from pathlib import Path

ROOT = Path.cwd().parent if Path.cwd().name == "app" else Path.cwd()

process = subprocess.Popen(
    [
        "python", "-m", "uvicorn",
        "app.api:app",
        "--host", "0.0.0.0",
        "--port", "8000"
    ],
    cwd=ROOT
)

print("API process:", process.pid)
```

When using a hosted JupyterLab/Datalab environment, open the application through that environment's port-8000 proxy. The proxy URL is environment-specific; `http://localhost:8000` may not be the correct browser address.

## API routes

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Serve the application |
| GET | `/api/images` | List image records |
| GET | `/api/statistics` | Return image and annotation statistics |
| POST | `/api/images/{image_id}/classify` | Classify an image |
| PUT | `/api/images/{image_id}/category` | Correct an image category |
| POST | `/api/images/{image_id}/detect` | Run prompt-based object detection |
| GET | `/api/images/{image_id}/annotations` | List annotations for one image |
| POST | `/api/images/{image_id}/annotations` | Save an annotation for one image |
| GET | `/api/annotations` | List annotations across all images |
| PUT | `/api/annotations/{annotation_id}` | Edit an annotation |
| DELETE | `/api/annotations/{annotation_id}` | Delete an annotation |
| GET | `/api/export/coco` | Export dataset and annotations as COCO JSON |

The live API schema is available at `/openapi.json` when the API is running.

## Dataset and database status

The last recorded database inspection reported:

- Image records in SQLite: **10,050**
- JPG files in the uploads folder: **10,000**
- Categorized image records: **10,050**
- Unclassified records: **0**
- Recorded classification failures: **0**
- SQLite integrity check: **`ok`**

A database inspection before the latest detection test reported **39 saved annotation rows**. On 30 November 2026, a further test saved three AI annotations for image ID `10165`; the project-wide annotation total has not been re-counted after that test. The global Saved Annotations browser page still requires separate end-to-end verification.


## Latest verification update — 30 November 2026

The backend server was restarted from the project root so that the running process loaded the current `app.api` implementation. A prompt-based detection test was then run against image ID `10165` (`vehicle_30.jpg`) using the prompt `car`.

| Check | Result |
|---|---|
| Detection endpoint | HTTP 200 |
| Returned detections | 3 car proposals |
| Saved annotations | 3 |
| Saved annotation IDs | 57, 58, 59 |
| Follow-up per-image GET | HTTP 200; all 3 annotations returned |
| Annotation source | `ai` |

This confirms that the tested detection endpoint now persists its returned proposals and that the per-image annotation endpoint retrieves them. The browser display of these boxes has not yet been confirmed. The project-wide annotation total and COCO export have not been re-counted/re-tested after this update.

## Image category distribution

The previously recorded image-level category counts were:

| Category | Images |
|---|---:|
| Animals | 3,703 |
| Other | 2,726 |
| Vehicles | 1,496 |
| Nature | 914 |
| Food | 478 |
| Buildings | 249 |
| Technology | 229 |
| People | 217 |
| Sports | 38 |
| **Total** | **10,050** |

These are model-assigned image categories. They are not ground-truth labels and must not be presented as a classification accuracy score.

Image `cifar100_04999_keyboard.jpg` (ID `10066`) was manually corrected to the Technology category.

## Annotation and COCO export notes

A previously recorded test annotation for image ID `10066` had:

- Label: `keyboard`
- Source: `ai`
- Returned confidence: `0.86`
- Bounding box: `[0, 0, 32, 32]`

The box covered the full 32 × 32 test image. This verifies the recorded save/retrieval workflow, but it does not demonstrate accurate object localization.

The earlier COCO export test returned 10,050 image entries, 1 annotation, and 1 category. Image-level classification categories are not the same as object-level bounding-box annotations.

## Testing status and limitations

| Area | Status |
|---|---|
| SQLite integrity | Passed in the last recorded check |
| Image listing and statistics API | Returned HTTP 200 in the last recorded backend test |
| Annotation create/retrieve/update | Tested in the recorded API checks |
| COCO export | Returned HTTP 200 in the recorded test |
| Global annotations endpoint | Route added; static checks passed; browser result still shows zero |
| Per-image AI annotation persistence | Verified 30 Nov 2026: 3 annotations saved and retrieved for image 10165 |
| Saved Annotations page | Implemented; end-to-end browser verification pending |
| Classification accuracy | Not measured; ground-truth labels are required |
| Detection IoU | Not measured; ground-truth bounding boxes are required |
| Docker deployment | Configuration prepared; image build and deployment not verified |

Model confidence is not the same as accuracy. Classification accuracy requires labelled evaluation data, and detection IoU requires ground-truth bounding boxes.

## Data safety

The working database is:

```text
data/database/visionlab.db
```

Uploaded images are stored under:

```text
data/uploads/
```

Back up the database and uploaded images before moving or modifying the project. Do not delete or recreate the database to troubleshoot frontend or proxy issues.

## Docker

A `Dockerfile`, `docker-compose.yml`, and `.dockerignore` have been prepared. Docker deployment has not been verified in the hosted environment because Docker Engine was unavailable there.

## Remaining work

1. Verify that the browser displays the three saved AI boxes for image 10165; then continue investigating the global Saved Annotations page if it still shows zero counts.
2. Verify `GET /api/annotations` through the actual hosted environment's API address.
3. Confirm that All, Manual, and AI filters and search work in the Saved Annotations page.
4. Confirm that opening a saved annotation loads the correct image and selects the matching bounding box.
5. Test upload, image filtering, category correction, annotation editing/deletion, and COCO download in the browser.
6. Build a labelled evaluation set before reporting classification accuracy or detection IoU.
7. Build and test Docker in an environment with Docker Engine.

---

**Documentation note:** Counts and test results in this README reflect the recorded development checks available as of 30 November 2026. Re-run the relevant checks before presenting them as final results.




