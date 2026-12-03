from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, model_validator
from typing import Self, Literal

app = FastAPI(title="BEACON - Incident Command Center", version="1.0.0")
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")
Severity = Literal["P1", "P2", "P3"]
Status = Literal["Open", "Investigating", "Resolved"]


class InputModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class IncidentCreate(InputModel):
    title: str = Field(min_length=1, max_length=160)
    service: str = Field(min_length=1, max_length=100)
    severity: Severity
    status: Status
    responder: str = Field(min_length=1, max_length=100)


class IncidentUpdate(InputModel):
    status: Status | None = None
    responder: str | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set or any(
            getattr(self, field) is None for field in self.model_fields_set
        ):
            raise ValueError("Provide status or responder; values cannot be null")
        return self


class TaskCreate(InputModel):
    task: str = Field(min_length=1, max_length=240)


class Task(BaseModel):
    id: str
    text: str
    completed: bool = False


class Incident(IncidentCreate):
    id: str
    tasks: list[Task] = Field(default_factory=list)


incidents: dict[str, Incident] = {
    "INC-001": Incident(
        id="INC-001", title="Checkout latency", service="Checkout API",
        severity="P1", status="Investigating", responder="Maya Chen",
        tasks=[
            Task(id="task-1", text="Inspect connection pool saturation"),
            Task(id="task-2", text="Confirm rollback readiness", completed=True),
        ],
    ),
    "INC-002": Incident(
        id="INC-002", title="Webhook retries", service="Event Gateway",
        severity="P2", status="Open", responder="Alex Rivera",
        tasks=[Task(id="task-3", text="Inspect webhook logs")],
    ),
    "INC-003": Incident(
        id="INC-003", title="Index refresh delayed", service="Search",
        severity="P3", status="Resolved", responder="Sam Patel",
        tasks=[Task(id="task-4", text="Monitor index performance", completed=True)],
    ),
}
next_incident_id = 4
next_task_id = 5


def find_incident(incident_id: str) -> Incident:
    incident = incidents.get(incident_id)
    if incident is None:
        raise HTTPException(404, "Incident not found")
    return incident


@app.get("/", include_in_schema=False)
async def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "healthy"}


@app.get("/incidents", response_model=list[Incident])
async def list_incidents(
    severity: Severity | None = None, status: Status | None = None,
) -> list[Incident]:
    return [
        incident for incident in incidents.values()
        if (severity is None or incident.severity == severity)
        and (status is None or incident.status == status)
    ]


@app.post("/incidents", status_code=201, response_model=Incident)
async def create_incident(body: IncidentCreate) -> Incident:
    global next_incident_id
    incident = Incident(id=f"INC-{next_incident_id:03}", **body.model_dump())
    incidents[incident.id] = incident
    next_incident_id += 1
    return incident


@app.get("/incidents/{id}", response_model=Incident)
async def get_incident(id: str) -> Incident:
    return find_incident(id)


@app.put("/incidents/{id}", response_model=Incident)
async def update_incident(id: str, body: IncidentUpdate) -> Incident:
    incident = find_incident(id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(incident, field, value)
    return incident


@app.post("/incidents/{id}/tasks", status_code=201, response_model=Task)
async def add_task(id: str, body: TaskCreate) -> Task:
    global next_task_id
    incident = find_incident(id)
    task = Task(id=f"task-{next_task_id}", text=body.task)
    incident.tasks.append(task)
    next_task_id += 1
    return task


@app.put("/incidents/{id}/tasks/{task_id}", response_model=Task)
async def complete_task(id: str, task_id: str) -> Task:
    incident = find_incident(id)
    task = next((task for task in incident.tasks if task.id == task_id), None)
    if task is None:
        raise HTTPException(404, "Recovery task not found")
    task.completed = True
    return task


class ReadinessResponse(BaseModel):
    incident_id: str
    ready: bool
    completed_tasks: int
    total_tasks: int
    blockers: list[str]
    rule_ids: list[str]


@app.get("/incidents/{id}/readiness", response_model=ReadinessResponse)
async def get_readiness(id: str) -> ReadinessResponse:
    incident = find_incident(id)
    total_tasks = len(incident.tasks)
    completed_tasks = sum(task.completed for task in incident.tasks)

    # Business rules IDs always included
    base_rule_ids = ["BR-RDY-001", "BR-RDY-004", "BR-RDY-005", "BR-RDY-006"]

    # Determine readiness and blockers
    if total_tasks == 0:
        ready = False
        blockers = ["NO_RECOVERY_EVIDENCE"]
        rule_ids = base_rule_ids + ["BR-RDY-002"]
    elif completed_tasks < total_tasks:
        ready = False
        blockers = ["INCOMPLETE_TASKS"]
        rule_ids = base_rule_ids + ["BR-RDY-003"]
    else:
        # At least one task and all completed
        ready = True
        blockers = []
        rule_ids = base_rule_ids

    return ReadinessResponse(
        incident_id=incident.id,
        ready=ready,
        completed_tasks=completed_tasks,
        total_tasks=total_tasks,
        blockers=blockers,
        rule_ids=rule_ids,
    )
