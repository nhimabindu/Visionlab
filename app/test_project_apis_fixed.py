
import sys
from pathlib import Path

PROJECT_ROOT = Path.cwd().parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def run_project_api_tests():

    from fastapi.testclient import TestClient
    from app.api import app
    from app.database import get_connection

    client = TestClient(app)

    test_project_id = None
    image_id = 1
    old_project_id = None
    image_changed = False

    print("VISIONLAB PROJECT API TESTS")

    try:
        # 1. Create project
        response = client.post(
            "/api/projects",
            json={
                "name": "Temporary API Test",
                "description": "Testing project APIs"
            }
        )

        print("CREATE:", response.status_code, response.text)
        assert response.status_code == 200
        test_project_id = response.json()["project"]["id"]

        # 2. List projects
        response = client.get("/api/projects")
        print("LIST:", response.status_code)
        assert response.status_code == 200

        # 3. Get project
        response = client.get(
            f"/api/projects/{test_project_id}"
        )
        print("GET:", response.status_code)
        assert response.status_code == 200

        # 4. Update project
        response = client.put(
            f"/api/projects/{test_project_id}",
            json={
                "name": "Updated API Test",
                "description": "Updated test description"
            }
        )
        print("UPDATE:", response.status_code)
        assert response.status_code == 200

        # 5. Test image assignment
        with get_connection() as connection:
            image = connection.execute(
                "SELECT id, project_id FROM images WHERE id = ?",
                (image_id,)
            ).fetchone()

        if image is not None:
            old_project_id = image["project_id"]

            response = client.put(
                f"/api/images/{image_id}/project",
                json={"project_id": test_project_id}
            )

            print("IMAGE ASSIGNMENT:", response.status_code)
            assert response.status_code == 200
            image_changed = True
        else:
            print("IMAGE ASSIGNMENT: SKIPPED")

        print("ALL API TESTS PASSED")

    finally:
        # Restore original image assignment
        if image_changed:
            with get_connection() as connection:
                connection.execute(
                    "UPDATE images SET project_id = ? WHERE id = ?",
                    (old_project_id, image_id)
                )

        # Delete temporary project
        if test_project_id is not None:
            response = client.delete(
                f"/api/projects/{test_project_id}"
            )
            print("CLEANUP:", response.status_code)

    print("TEST FINISHED")


if __name__ == "__main__":
    run_project_api_tests()
