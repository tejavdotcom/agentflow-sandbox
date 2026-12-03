import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.fixture
def incident():
    response = client.post("/incidents", json={
        "title": "Test checkout latency", "affected_service": "Test API",
        "severity": "P1", "status": "Open", "responder": "Test responder",
    })
    assert response.status_code == 201
    return response.json()


def test_create_incident(incident):
    assert incident["id"] > 0
    assert incident["tasks"] == []
    assert client.get(f"/incidents/{incident['id']}").json() == incident


def test_list_incidents(incident):
    response = client.get("/incidents")
    assert response.status_code == 200
    assert incident["id"] in {item["id"] for item in response.json()}


def test_combined_filters(incident):
    response = client.get("/incidents", params={"severity": "P1", "status": "Open"})
    assert response.status_code == 200
    assert incident["id"] in {item["id"] for item in response.json()}
    assert all(item["severity"] == "P1" and item["status"] == "Open" for item in response.json())
    assert client.get("/incidents?severity=invalid").status_code == 422


@pytest.mark.parametrize("changes", [{"severity": "P0"}, {"status": "unknown"}, {"title": "   "}])
def test_invalid_incident(changes):
    body = {"title": "Validation", "affected_service": "API", "severity": "P1",
            "status": "Open", "responder": "Maya"}
    assert client.post("/incidents", json={**body, **changes}).status_code == 422


def test_missing_fields():
    assert client.post("/incidents", json={}).status_code == 422


def test_update_incident(incident):
    path = f"/incidents/{incident['id']}"
    response = client.put(path, json={"status": "Resolved", "responder": "Alex"})
    assert response.status_code == 200
    stored = client.get(path).json()
    assert stored["status"] == "Resolved" and stored["responder"] == "Alex"
    assert stored["title"] == incident["title"]
    assert client.put(path, json={"status": "bad", "responder": "Alex"}).status_code == 422


def test_add_and_complete_task(incident):
    path = f"/incidents/{incident['id']}"
    response = client.post(path + "/tasks", json={"task": "Check pool saturation"})
    assert response.status_code == 201
    task = response.json()
    assert task["description"] == "Check pool saturation" and task["completed"] is False
    endpoint = path + f"/tasks/{task['id']}"
    assert client.put(endpoint).json()["completed"] is True
    assert client.put(endpoint).json()["completed"] is True
    assert client.get(path).json()["tasks"][0]["completed"] is True


def test_task_validation_and_missing_task(incident):
    path = f"/incidents/{incident['id']}"
    assert client.post(path + "/tasks", json={"task": " "}).status_code == 422
    assert client.put(path + "/tasks/999999").status_code == 404
    assert client.put(path + "/tasks/0").status_code == 404


def test_missing_incident():
    path = "/incidents/999999"
    assert client.get(path).status_code == 404
    assert client.put(path, json={"status": "Resolved", "responder": "Alex"}).status_code == 404
    assert client.post(path + "/tasks", json={"task": "Inspect"}).status_code == 404
    assert client.put(path + "/tasks/1").status_code == 404


def test_home_and_health():
    response = client.get("/")
    assert response.status_code == 200 and "text/html" in response.headers["content-type"]
    assert "Beacon" in response.text
    assert client.get("/health").json() == {"status": "healthy"}
