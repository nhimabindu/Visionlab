import sqlite3
from PIL import Image

from app.config import DATABASE_PATH


def get_connection():
    """Create a connection to the VisionLab database."""

    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def create_tables():
    """Create tables and safely migrate the existing database."""

    with get_connection() as connection:

        # --------------------------------
        # PROJECTS
        # --------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # --------------------------------
        # LABELS
        # --------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS labels (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                color TEXT DEFAULT '#9875ff',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (project_id)
                    REFERENCES projects(id)
                    ON DELETE CASCADE,

                UNIQUE(project_id, name)
            )
        """)

        # --------------------------------
        # IMAGES
        # --------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                width INTEGER,
                height INTEGER,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # --------------------------------
        # IMAGE CLASSIFICATION COLUMNS
        # --------------------------------

        image_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(images)").fetchall()
        }
        for column, definition in [
            ("category", "TEXT DEFAULT 'Unclassified'"),
            ("category_confidence", "REAL"),
            ("category_source", "TEXT DEFAULT 'manual'")
        ]:
            if column not in image_columns:
                connection.execute(f"ALTER TABLE images ADD COLUMN {column} {definition}")

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_images_category ON images(category)
        """)

        # --------------------------------
        # ANNOTATIONS
        # --------------------------------

        connection.execute("""
            CREATE TABLE IF NOT EXISTS annotations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                image_id INTEGER NOT NULL,
                label TEXT NOT NULL,
                x_min REAL NOT NULL,
                y_min REAL NOT NULL,
                x_max REAL NOT NULL,
                y_max REAL NOT NULL,
                confidence REAL,
                source TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (image_id)
                    REFERENCES images(id)
                    ON DELETE CASCADE
            )
        """)

        # --------------------------------
        # CHECK EXISTING COLUMNS
        # --------------------------------

        image_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(images)"
            ).fetchall()
        }

        annotation_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(annotations)"
            ).fetchall()
        }

        # Add missing image dimensions.

        if "width" not in image_columns:
            connection.execute(
                "ALTER TABLE images ADD COLUMN width INTEGER"
            )

        if "height" not in image_columns:
            connection.execute(
                "ALTER TABLE images ADD COLUMN height INTEGER"
            )

        # Add project association to existing images.

        if "project_id" not in image_columns:
            connection.execute("""
                ALTER TABLE images
                ADD COLUMN project_id INTEGER
                REFERENCES projects(id)
            """)

        # Add label association to existing annotations.

        if "label_id" not in annotation_columns:
            connection.execute("""
                ALTER TABLE annotations
                ADD COLUMN label_id INTEGER
                REFERENCES labels(id)
            """)

        # --------------------------------
        # CREATE DEFAULT PROJECT
        # --------------------------------

        default_project = connection.execute("""
            SELECT id
            FROM projects
            WHERE name = 'Legacy Dataset'
            ORDER BY id
            LIMIT 1
        """).fetchone()

        if default_project is None:

            cursor = connection.execute("""
                INSERT INTO projects (name, description)
                VALUES (?, ?)
            """, (
                "Legacy Dataset",
                "Existing images and annotations migrated from VisionLab."
            ))

            default_project_id = cursor.lastrowid

        else:
            default_project_id = default_project["id"]

        # Assign existing images to the default project.

        connection.execute("""
            UPDATE images
            SET project_id = ?
            WHERE project_id IS NULL
        """, (default_project_id,))

        # --------------------------------
        # MIGRATE EXISTING LABELS
        # --------------------------------

        existing_labels = connection.execute("""
            SELECT DISTINCT label
            FROM annotations
            WHERE label IS NOT NULL AND TRIM(label) != ''
        """).fetchall()

        for row in existing_labels:

            label_name = row["label"].strip()

            connection.execute("""
                INSERT OR IGNORE INTO labels (
                    project_id, name, color
                )
                VALUES (?, ?, ?)
            """, (
                default_project_id,
                label_name,
                "#9875ff"
            ))

        # Connect existing annotations to their labels.

        connection.execute("""
            UPDATE annotations
            SET label_id = (
                SELECT labels.id
                FROM labels
                JOIN images
                    ON images.project_id = labels.project_id
                WHERE images.id = annotations.image_id
                  AND labels.name = annotations.label
            )
            WHERE label_id IS NULL
        """)

        # --------------------------------
        # REPAIR IMAGE DIMENSIONS
        # --------------------------------

        rows = connection.execute("""
            SELECT id, file_path
            FROM images
            WHERE width IS NULL OR height IS NULL
        """).fetchall()

        for row in rows:

            try:
                with Image.open(row["file_path"]) as image:
                    width, height = image.size

                connection.execute("""
                    UPDATE images
                    SET width = ?, height = ?
                    WHERE id = ?
                """, (width, height, row["id"]))

            except (OSError, ValueError):
                print(
                    f"Could not read dimensions for image ID {row['id']}"
                )

    print("VisionLab database initialized successfully!")


def initialize_database():
    """Backward-compatible function for the old main.py."""
    create_tables()


if __name__ == "__main__":
    create_tables()