from fastapi import APIRouter

from app.api.dependencies import PortfolioServiceDep, VisitorDep
from app.models.schemas.portfolio import PortfolioRead

router = APIRouter(tags=["portfolio"])


@router.get("/portfolio")
def get_portfolio(service: PortfolioServiceDep, visitor: VisitorDep) -> PortfolioRead:
    """What this browser's processes consume today, from the latest analysis of each.

    On the public demo only the processes this browser created count (ADR 0019).
    """
    return service.summary(visitor)
