from pathlib import Path

# Main project directory
BASE_DIR = Path(__file__).resolve().parent.parent

# Application directories
APP_DIR = BASE_DIR / "app"
DATA_DIR = BASE_DIR / "data"

# Image directories
UPLOAD_DIR = DATA_DIR / "uploads"
DATASET_DIR = DATA_DIR / "dataset" / "images"

# Annotation directory
ANNOTATION_DIR = DATA_DIR / "annotations"

# Database configuration
DATABASE_DIR = DATA_DIR / "database"
DATABASE_PATH = DATABASE_DIR / "visionlab.db"

# AI model configuration
MODEL_ID = "IDEA-Research/grounding-dino-tiny"
DEVICE = "cpu"

# Detection thresholds
BOX_THRESHOLD = 0.20
TEXT_THRESHOLD = 0.15

# Create required directories
for directory in [
    UPLOAD_DIR,
    DATASET_DIR,
    ANNOTATION_DIR,
    DATABASE_DIR
]:
    directory.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":

    print("=" * 45)
    print("VISIONLAB CONFIGURATION")
    print("=" * 45)

    print("Project:", BASE_DIR)
    print("Uploads:", UPLOAD_DIR)
    print("Dataset:", DATASET_DIR)
    print("Annotations:", ANNOTATION_DIR)
    print("Database:", DATABASE_PATH)

    print("AI Model:", MODEL_ID)
    print("Device:", DEVICE)

    print("\nConfiguration loaded successfully!")