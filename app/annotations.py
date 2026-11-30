import sqlite3

from app.database import get_connection


def save_annotation(
    image_id,
    label,
    x_min,
    y_min,
    x_max,
    y_max,
    confidence=None,
    source="manual"
):
    """Save an approved bounding-box annotation."""

    if source not in {"manual", "ai"}:
        raise ValueError("Source must be 'manual' or 'ai'.")

    if not label.strip():
        raise ValueError("Annotation label cannot be empty.")

    if x_min >= x_max or y_min >= y_max:
        raise ValueError("Invalid bounding-box coordinates.")

    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO annotations (
                image_id, label, x_min, y_min,
                x_max, y_max, confidence, source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                image_id,
                label.strip(),
                x_min,
                y_min,
                x_max,
                y_max,
                confidence,
                source
            )
        )

        return cursor.lastrowid


def get_annotations(image_id):
    """Retrieve all annotations belonging to an image."""

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM annotations
            WHERE image_id = ?
            ORDER BY id
            """,
            (image_id,)
        ).fetchall()

    return [dict(row) for row in rows]


def delete_annotation(annotation_id):
    """Delete an annotation by its ID."""

    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM annotations WHERE id = ?",
            (annotation_id,)
        )

        return cursor.rowcount > 0