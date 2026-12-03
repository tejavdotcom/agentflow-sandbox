import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


@pytest.fixture
def payload():
    return {
        "title": "Recovery demo", "service": "Payments API", "severity": "P2",
        "status": "Open", "responder": "Taylor Morgan",
    }


@pytest.fixture
def incident(client, payload):
    response = client.post("/incidents", json=payload)
    assert response.status_code == 201
    return response.json()


def test_create_and_retrieve_trims_input(client, payload):
    payload["title"] = "  Recovery demo  "
    created = client.post("/incidents", json=payload)
    assert created.status_code == 201
    incident = created.json()
    assert incident["title"] == "Recovery demo"
    assert incident["tasks"] == []
    assert client.get(f"/incidents/{incident['id']}").json() == incident


def test_combined_filters(client, incident):
    rows = client.get("/incidents", params={"severity": "P2", "status": "Open"}).json()
    assert incident["id"] in {row["id"] for row in rows}
    assert all(row["severity"] == "P2" and row["status"] == "Open" for row in rows)
    assert incident["id"] not in {
        row["id"] for row in client.get("/incidents", params={"severity": "P1"}).json()
    }


@pytest.mark.parametrize("field,value", [
    ("title", ""), ("title", "   "), ("service", "\t"), ("responder", " "),
    ("severity", "P0"), ("status", "Closed"),
])
def test_invalid_create(client, payload, field, value):
    payload[field] = value
    assert client.post("/incidents", json=payload).status_code == 422


def test_missing_field(client, payload):
    del payload["service"]
    assert client.post("/incidents", json=payload).status_code == 422


def test_partial_updates_preserve_other_fields(client, incident):
    url = f"/incidents/{incident['id']}"
    updated = client.put(url, json={"responder": "  Morgan Lee  "})
    assert updated.status_code == 200
    assert updated.json()["responder"] == "Morgan Lee"
    assert updated.json()["title"] == incident["title"]
    assert updated.json()["status"] == incident["status"]
    assert client.put(url, json={"status": "Resolved"}).status_code == 200
    assert client.get(url).json()["status"] == "Resolved"


@pytest.mark.parametrize("body", [
    {}, {"responder": "   "}, {"status": "Closed"},
    {"status": None}, {"responder": None}, {"title": "Not editable here"},
])
def test_invalid_updates_do_not_mutate(client, incident, body):
    url = f"/incidents/{incident['id']}"
    assert client.put(url, json=body).status_code == 422
    assert client.get(url).json() == incident


def test_task_creation_completion_and_idempotence(client, incident):
    url = f"/incidents/{incident['id']}"
    first = client.post(url + "/tasks", json={"task": "  Confirm recovery  "})
    second = client.post(url + "/tasks", json={"task": "Check metrics"})
    assert first.status_code == second.status_code == 201
    task = first.json()
    assert task["id"] != second.json()["id"]
    assert task["text"] == "Confirm recovery"
    assert task["completed"] is False
    task_url = url + "/tasks/" + task["id"]
    complete = client.put(task_url)
    assert complete.status_code == 200
    assert complete.json()["completed"] is True
    assert client.put(task_url).json() == complete.json()
    tasks = client.get(url).json()["tasks"]
    assert len(tasks) == 2
    assert next(t for t in tasks if t["id"] == task["id"])["completed"] is True


@pytest.mark.parametrize("body", [{"task": "   "}, {"task": ""}, {}])
def test_invalid_tasks(client, incident, body):
    url = f"/incidents/{incident['id']}"
    assert client.post(url + "/tasks", json=body).status_code == 422
    assert client.get(url).json()["tasks"] == []


def test_unknown_ids(client, incident):
    assert client.get("/incidents/missing").status_code == 404
    assert client.put("/incidents/missing", json={"status": "Open"}).status_code == 404
    assert client.post("/incidents/missing/tasks", json={"task": "Check"}).status_code == 404
    assert client.put("/incidents/missing/tasks/missing").status_code == 404
    assert client.put(f"/incidents/{incident['id']}/tasks/missing").status_code == 404


@pytest.mark.parametrize("params", [{"severity": "P0"}, {"status": "Closed"}])
def test_invalid_filters(client, params):
    assert client.get("/incidents", params=params).status_code == 422
