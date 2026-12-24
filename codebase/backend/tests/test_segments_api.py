"""The API returns all five named groups and no customer-level data."""
# A fake browser that calls the app without starting a server
from fastapi.testclient import TestClient

# The application being tested
from app.core.security import Role, create_token
from app.main import app


def test_segments_returns_every_group():
    # Call the route
    response = TestClient(app).get("/segments", headers={"Authorization": f"Bearer {create_token('viewer', Role.VIEWER)}"})
    # 200 = success
    assert response.status_code == 200
    body = response.json()
    # Five groups that together hold every customer
    assert len(body["groups"]) == 5
    assert sum(group["size"] for group in body["groups"]) == body["customers"] == 5200
    # Example customers are not sent to the browser
    assert "examples" not in body["groups"][0]


def test_segments_needs_a_login():
    # No token, no groups
    assert TestClient(app).get("/segments").status_code == 401
