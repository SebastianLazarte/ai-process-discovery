from uuid import UUID

from fastapi import APIRouter, status

from app.api.dependencies import ProcessServiceDep, UsageServiceDep, VisitorDep
from app.models.schemas.process import (
    ProcessCreate,
    ProcessRead,
    ProcessSummary,
    ProcessUpdate,
    StepCreate,
    StepOrder,
    StepUpdate,
)
from app.services.usage_service import UsageEvent

router = APIRouter(tags=["processes"])


@router.post("/processes", status_code=status.HTTP_201_CREATED)
def create_process(
    data: ProcessCreate, service: ProcessServiceDep, usage: UsageServiceDep, visitor: VisitorDep
) -> ProcessRead:
    process = service.create(data, visitor)
    usage.record(UsageEvent.PROCESS_CREATED)
    return process


@router.get("/processes")
def list_processes(service: ProcessServiceDep, visitor: VisitorDep) -> list[ProcessSummary]:
    """Every process, or on the public demo only those this browser created (ADR 0019)."""
    return service.list(visitor)


@router.get("/processes/{process_id}")
def get_process(process_id: UUID, service: ProcessServiceDep) -> ProcessRead:
    return service.get(process_id)


@router.patch("/processes/{process_id}")
def update_process(
    process_id: UUID, data: ProcessUpdate, service: ProcessServiceDep
) -> ProcessRead:
    return service.update(process_id, data)


@router.delete("/processes/{process_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_process(process_id: UUID, service: ProcessServiceDep) -> None:
    service.delete(process_id)


@router.post("/processes/{process_id}/steps", status_code=status.HTTP_201_CREATED)
def add_step(process_id: UUID, data: StepCreate, service: ProcessServiceDep) -> ProcessRead:
    return service.add_step(process_id, data)


@router.put("/processes/{process_id}/steps/order")
def reorder_steps(process_id: UUID, data: StepOrder, service: ProcessServiceDep) -> ProcessRead:
    return service.reorder_steps(process_id, data)


@router.patch("/steps/{step_id}")
def update_step(step_id: UUID, data: StepUpdate, service: ProcessServiceDep) -> ProcessRead:
    return service.update_step(step_id, data)


@router.delete("/steps/{step_id}")
def delete_step(step_id: UUID, service: ProcessServiceDep) -> ProcessRead:
    return service.delete_step(step_id)
