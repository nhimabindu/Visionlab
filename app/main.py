"""
VisionLab – Main Development Script

Run this file from JupyterLab's notebook interface or import it from a notebook.
It checks the project layout, database, and registered FastAPI routes.

Expected location:
    <project-root>/app/main.py

This script does not start the web server.
"""

import sys
from pathlib import Path


def configure_project_path():
    """Add the VisionLab project root to Python's import path."""
    script_dir = Path(__file__).resolve().parent
    project_root = script_dir.parent if script_dir.name == "app" else script_dir

    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    return project_root


def check_project_files(project_root):
    """Report whether the core application files exist."""
    required_paths = [
        project_root / "app" / "database.py",
        project_root / "app" / "api.py",
        project_root / "app" / "config.py",
        project_root / "frontend" / "index.html",
        project_root / "frontend" / "app.js",
    ]

    print("\nPROJECT FILE CHECK:")
    for path in required_paths:
        status = "OK" if path.exists() else "MISSING"
        print(f"{status:8} {path.relative_to(project_root)}")


def verify_database():
    """Initialize and verify the database without deleting existing records."""
    from app.database import create_tables, get_connection

    create_tables()

    with get_connection() as connection:
        tables = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
            ORDER BY name
        """).fetchall()

        print("\nDATABASE TABLES:")
        for table in tables:
            print("-", table["name"])

        print("\nRECORD COUNTS:")
        for table_name in ("projects", "labels", "images", "annotations"):
            count = connection.execute(
                f"SELECT COUNT(*) FROM {table_name}"
            ).fetchone()[0]
            print(f"{table_name}: {count}")

        print("\nPROJECTS:")
        projects = connection.execute(
            "SELECT * FROM projects ORDER BY id"
        ).fetchall()
        for project in projects:
            print(dict(project))

        print("\nDATABASE INTEGRITY:")
        print(connection.execute("PRAGMA integrity_check").fetchone()[0])


def inspect_api_routes():
    """Print the routes registered by the current FastAPI application."""
    from app.api import app

    print("\nREGISTERED API ROUTES:")
    for route in app.routes:
        methods = sorted(getattr(route, "methods", []) or [])
        route_path = getattr(route, "path", "")
        if route_path:
            print(f"{','.join(methods):12} {route_path}")


def main():
    project_root = configure_project_path()
    print("VisionLab project root:", project_root)
    check_project_files(project_root)
    verify_database()
    inspect_api_routes()


if __name__ == "__main__":
    main()
