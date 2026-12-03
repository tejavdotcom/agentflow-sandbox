import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

# Helper to create an incident
def create_incident(title="Test Incident", service="Test Service", severity="P2", status="Open", responder="Tester"):
    response = client.post("/incidents", json={"title": title, "service": service, "severity": severity, "status": status, "responder": responder})
    assert response.status_code == 201
    return response.json()

# Helper to add a task
def add_task(incident_id, task_text="Test Task"):
    response = client.post(f"/incidents/{incident_id}/tasks", json={"task": task_text})
    assert response.status_code == 201
    return response.json()

# Helper to complete a task
def complete_task(incident_id, task_id):
    response = client.put(f"/incidents/{incident_id}/tasks/{task_id}")
    assert response.status_code == 200
    return response.json()

# RDY-T01: Empty tasks returns ready=false with NO_RECOVERY_EVIDENCE
def test_readiness_empty_tasks():
    incident = create_incident()
    readiness = client.get(f"/incidents/{incident['id']}/readiness")
    assert readiness.status_code == 200
    data = readiness.json()
    assert data["incident_id"] == incident["id"]
    assert data["ready"] is False
    assert data["completed_tasks"] == 0
    assert data["total_tasks"] == 0
    assert data["blockers"] == ["NO_RECOVERY_EVIDENCE"]
    assert "BR-RDY-002" in data["rule_ids"]
    # Always includes these rule ids
    for rid in ["BR-RDY-001", "BR-RDY-004", "BR-RDY-005", "BR-RDY-006"]:
        assert rid in data["rule_ids"]

# RDY-T02: Partial completion returns ready=false with INCOMPLETE_TASKS
def test_readiness_partial_tasks():
    incident = create_incident()
    task1 = add_task(incident["id"], "Task 1")
    task2 = add_task(incident["id"], "Task 2")
    complete_task(incident["id"], task1["id"])
    readiness = client.get(f"/incidents/{incident['id']}/readiness")
    assert readiness.status_code == 200
    data = readiness.json()
    assert data["ready"] is False
    assert data["completed_tasks"] == 1
    assert data["total_tasks"] == 2
    assert data["blockers"] == ["INCOMPLETE_TASKS"]
    assert "BR-RDY-003" in data["rule_ids"]

# RDY-T03: All tasks complete returns ready=true with no blockers
def test_readiness_all_tasks_complete():
    incident = create_incident()
    task1 = add_task(incident["id"], "Task 1")
    task2 = add_task(incident["id"], "Task 2")
    complete_task(incident["id"], task1["id"])
    complete_task(incident["id"], task2["id"])
    readiness = client.get(f"/incidents/{incident['id']}/readiness")
    assert readiness.status_code == 200
    data = readiness.json()
    assert data["ready"] is True
    assert data["completed_tasks"] == 2
    assert data["total_tasks"] == 2
    assert data["blockers"] == []
    for rid in ["BR-RDY-001", "BR-RDY-004", "BR-RDY-005", "BR-RDY-006"]:
        assert rid in data["rule_ids"]

# RDY-T04: Read-only GET does not mutate incident
def test_readiness_get_is_read_only():
    incident = create_incident()
    task = add_task(incident["id"], "Task")
    # Save incident state before
    before = client.get(f"/incidents/{incident['id']}").json()
    readiness1 = client.get(f"/incidents/{incident['id']}/readiness")
    readiness2 = client.get(f"/incidents/{incident['id']}/readiness")
    # Incident state after repeated reads
    after = client.get(f"/incidents/{incident['id']}").json()
    assert before == after

# RDY-T05: Existing PUT /incidents/{id} behavior remains unchanged
def test_update_incident_status_and_responder():
    incident = create_incident()
    # Update status and responder
    response = client.put(f"/incidents/{incident['id']}", json={"status": "Investigating", "responder": "New Responder"})
    assert response.status_code == 200
    updated = response.json()
    assert updated["status"] == "Investigating"
    assert updated["responder"] == "New Responder"
    # Confirm readiness advisory unaffected
    readiness = client.get(f"/incidents/{incident['id']}/readiness")
    assert readiness.status_code == 200

# RDY-T06: Unknown incident returns 404
def test_readiness_unknown_incident_404():
    response = client.get("/incidents/INC-999/readiness")
    assert response.status_code == 404

# RDY-T07: UI advisory card shows correct wording and updates
def test_ui_readiness_advisory_card():
    # Create incident with no tasks
    incident = create_incident()
    # Fetch main page HTML
    main_html = client.get("/").text
    assert "BEACON - Incident Command Center" in main_html
    # Open incident workspace (simulate UI fetch of incident detail page)
    incident_detail = client.get(f"/incidents/{incident['id']}")
    assert incident_detail.status_code == 200
    # The UI advisory card is rendered client-side; simulate readiness fetch
    readiness = client.get(f"/incidents/{incident['id']}/readiness")
    data = readiness.json()
    # Check readiness data correctness
    assert data["ready"] is False
    assert data["blockers"] == ["NO_RECOVERY_EVIDENCE"]
    # Add a task and check readiness updates
    task = add_task(incident["id"], "UI Test Task")
    readiness_partial = client.get(f"/incidents/{incident['id']}/readiness").json()
    assert readiness_partial["ready"] is False
    assert readiness_partial["blockers"] == ["INCOMPLETE_TASKS"]
    # Complete the task and check readiness updates
    complete_task(incident["id"], task["id"])
    readiness_complete = client.get(f"/incidents/{incident['id']}/readiness").json()
    assert readiness_complete["ready"] is True
    assert readiness_complete["blockers"] == []

# Additional test: Verify that the UI advisory text includes the mandatory disclaimer
def test_ui_advisory_mandatory_disclaimer_in_html():
    # Fetch the main page HTML
    html = client.get("/").text
    # The disclaimer text is in the static index.html
    assert "Task evidence only - not proof of service health." in html

# Additional test: Verify that readiness GET does not reopen resolved incident
def test_readiness_does_not_reopen_resolved_incident():
    # Create incident with status Resolved and incomplete task
    incident = create_incident(status="Resolved")
    task = add_task(incident["id"], "Incomplete Task")
    readiness = client.get(f"/incidents/{incident['id']}/readiness")
    assert readiness.status_code == 200
    data = readiness.json()
    assert data["ready"] is False
    # Incident status remains Resolved
    incident_after = client.get(f"/incidents/{incident['id']}").json()
    assert incident_after["status"] == "Resolved"

# Additional test: Verify 422 on invalid readiness request (not applicable here since no body, but test unknown path)
def test_readiness_invalid_method():
    response = client.post("/incidents/INC-001/readiness", json={})
    assert response.status_code == 405  # Method Not Allowed
