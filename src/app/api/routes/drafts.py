from fastapi import APIRouter, Depends

from app.api.dependencies import DraftServiceDep, require_process_drafts
from app.models.schemas.draft import ProcessDraft, ProcessDraftCreate

router = APIRouter(tags=["drafts"])


@router.post(
    "/process-drafts",
    dependencies=[Depends(require_process_drafts)],
    responses={
        404: {"description": "AI drafts are not enabled on this deployment"},
        503: {"description": "The LLM could not draft the process; use the manual form"},
    },
)
def draft_process(data: ProcessDraftCreate, service: DraftServiceDep) -> ProcessDraft:
    """Steps with qualitative traits drafted from a description. Nothing is stored."""
    return service.draft(data)
