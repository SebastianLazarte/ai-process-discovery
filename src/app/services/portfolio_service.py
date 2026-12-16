"""What this browser's processes consume today, from their latest analyses (PDR 004, RS-112).

The figures come from the current state stored with the latest analysis of each process, so
editing a process changes the overview only once it is analysed again. The domain adds them
up; this service reads them and presents the result.
"""

from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.domain.decimals import present_hours, present_money, present_shares
from app.domain.portfolio import Baseline, PortfolioProcess, PortfolioSummary, summarise_portfolio
from app.models.persistence import AnalysisORM
from app.models.schemas.portfolio import NotAnalysedOut, PortfolioRead, PortfolioRowOut
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.process_repository import ProcessRepository


class PortfolioService:
    def __init__(self, session: Session) -> None:
        self._processes = ProcessRepository(session)
        self._analyses = AnalysisRepository(session)

    def summary(self, visitor_id: UUID | None = None) -> PortfolioRead:
        """Every process, or on the public demo only the visitor's (ADR 0019)."""
        processes = [process for process, _ in self._processes.list(visitor_id)]
        latest = {
            analysis.process_id: _baseline(analysis)
            for analysis in self._analyses.latest_for_processes([p.id for p in processes])
        }
        return _present(
            summarise_portfolio(
                [
                    PortfolioProcess(process_id=p.id, name=p.name, baseline=latest.get(p.id))
                    for p in processes
                ]
            )
        )


def _baseline(analysis: AnalysisORM) -> Baseline:
    state = analysis.result["current_state"]
    cost = state["monthly_cost"]
    return Baseline(
        analysis_id=analysis.id,
        monthly_hours=Decimal(state["monthly_hours"]),
        monthly_cost=None if cost is None else Decimal(cost),
    )


def _present(summary: PortfolioSummary) -> PortfolioRead:
    known = [row.cost_share for row in summary.rows if row.cost_share is not None]
    shares = iter(present_shares(known))
    return PortfolioRead(
        monthly_hours=present_hours(summary.monthly_hours),
        monthly_cost=None if summary.monthly_cost is None else present_money(summary.monthly_cost),
        analysed_count=summary.analysed_count,
        known_cost_count=summary.known_cost_count,
        rows=[
            PortfolioRowOut(
                process_id=row.process_id,
                analysis_id=row.analysis_id,
                name=row.name,
                monthly_hours=present_hours(row.monthly_hours),
                monthly_cost=None if row.monthly_cost is None else present_money(row.monthly_cost),
                cost_share=None if row.cost_share is None else next(shares),
                cost_unknown_reason=row.cost_unknown_reason,
            )
            for row in summary.rows
        ],
        not_analysed=[
            NotAnalysedOut(process_id=p.process_id, name=p.name) for p in summary.not_analysed
        ],
    )
