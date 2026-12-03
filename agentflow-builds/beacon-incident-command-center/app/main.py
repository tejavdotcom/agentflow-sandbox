from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

app = FastAPI(title="Beacon Incident Command Center", version="1.0.0")
Severity = Literal["P1", "P2", "P3"]
Status = Literal["Open", "Investigating", "Resolved"]


class InputModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class IncidentCreate(InputModel):
    title: str = Field(min_length=1, max_length=160)
    affected_service: str = Field(min_length=1, max_length=100)
    severity: Severity
    status: Status = "Open"
    responder: str = Field(min_length=1, max_length=100)


class IncidentUpdate(InputModel):
    status: Status
    responder: str = Field(min_length=1, max_length=100)


class TaskCreate(InputModel):
    description: str = Field(
        min_length=1, max_length=240,
        validation_alias=AliasChoices("task", "description"),
    )


class Task(BaseModel):
    id: int
    description: str
    completed: bool = False


class Incident(IncidentCreate):
    id: int
    tasks: list[Task] = Field(default_factory=list)


incidents: dict[int, Incident] = {
    1: Incident(id=1, title="Checkout latency above threshold",
                affected_service="Checkout API", severity="P1", status="Investigating",
                responder="Maya Chen",
                tasks=[Task(id=1, description="Inspect connection pool saturation"),
                       Task(id=2, description="Confirm rollback readiness", completed=True)]),
    2: Incident(id=2, title="Elevated webhook retry rate",
                affected_service="Event Gateway", severity="P2", status="Open",
                responder="Alex Rivera",
                tasks=[Task(id=1, description="Check downstream queue depth")]),
    3: Incident(id=3, title="Search index refresh delayed",
                affected_service="Search", severity="P3", status="Resolved",
                responder="Sam Patel",
                tasks=[Task(id=1, description="Rebuild the demo index", completed=True)]),
}
next_incident_id = 4


def find_incident(incident_id: int) -> Incident:
    incident = incidents.get(incident_id)
    if incident is None:
        raise HTTPException(404, "Incident not found")
    return incident


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/incidents", status_code=201, response_model=Incident)
def create_incident(body: IncidentCreate) -> Incident:
    global next_incident_id
    incident = Incident(id=next_incident_id, **body.model_dump())
    incidents[incident.id] = incident
    next_incident_id += 1
    return incident


@app.get("/incidents", response_model=list[Incident])
def list_incidents(severity: Severity | None = None, status: Status | None = None) -> list[Incident]:
    return [
        incident for incident in incidents.values()
        if (severity is None or incident.severity == severity)
        and (status is None or incident.status == status)
    ]


@app.get("/incidents/{id}", response_model=Incident)
def get_incident(id: int) -> Incident:
    return find_incident(id)


@app.put("/incidents/{id}", response_model=Incident)
def update_incident(id: int, body: IncidentUpdate) -> Incident:
    incident = find_incident(id)
    incident.status = body.status
    incident.responder = body.responder
    return incident


@app.post("/incidents/{id}/tasks", status_code=201, response_model=Task)
def add_task(id: int, body: TaskCreate) -> Task:
    incident = find_incident(id)
    task = Task(id=len(incident.tasks) + 1, description=body.description)
    incident.tasks.append(task)
    return task


@app.put("/incidents/{id}/tasks/{task_id}", response_model=Task)
def complete_task(id: int, task_id: int) -> Task:
    incident = find_incident(id)
    task = next((task for task in incident.tasks if task.id == task_id), None)
    if task is None:
        raise HTTPException(404, "Recovery task not found")
    task.completed = True
    return task


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "healthy"}
