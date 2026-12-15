"""What a set of processes consumes today, from the latest analysis of each (PDR 004, RS-111).

Each analysed process brings the current state stored with its latest analysis: monthly
hours, and a monthly cost that is unknown when the hourly cost was not set. Then:

    monthly_hours    = sum of the hours of every analysed process
    monthly_cost     = sum of the known costs; None when no cost is known, never 0
    cost_share(row)  = row cost / monthly_cost; None for an unknown cost, or a known total of 0

Rows go from the largest monthly cost down, unknown costs last (largest hours first), and
equal values by name. A process with no analysis counts in no total and is listed apart.
Shares keep full precision; ``present_shares`` rounds them so they add up to exactly 1.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from app.domain.decimals import ZERO

COST_UNKNOWN_REASON = "Hourly cost not set"


@dataclass(frozen=True, slots=True)
class Baseline:
    """The current state stored with the latest analysis of a process."""

    analysis_id: UUID
    monthly_hours: Decimal
    monthly_cost: Decimal | None


@dataclass(frozen=True, slots=True)
class PortfolioProcess:
    process_id: UUID
    name: str
    baseline: Baseline | None


@dataclass(frozen=True, slots=True)
class PortfolioRow:
    process_id: UUID
    analysis_id: UUID
    name: str
    monthly_hours: Decimal
    monthly_cost: Decimal | None
    cost_share: Decimal | None
    cost_unknown_reason: str | None


@dataclass(frozen=True, slots=True)
class NotAnalysed:
    process_id: UUID
    name: str


@dataclass(frozen=True, slots=True)
class PortfolioSummary:
    monthly_hours: Decimal
    monthly_cost: Decimal | None
    analysed_count: int
    known_cost_count: int
    rows: tuple[PortfolioRow, ...]
    not_analysed: tuple[NotAnalysed, ...]


def summarise_portfolio(processes: Sequence[PortfolioProcess]) -> PortfolioSummary:
    analysed = [(p, p.baseline) for p in processes if p.baseline is not None]
    known_costs = [b.monthly_cost for _, b in analysed if b.monthly_cost is not None]
    cost_total = sum(known_costs, start=ZERO) if known_costs else None
    rows = [
        PortfolioRow(
            process_id=process.process_id,
            analysis_id=baseline.analysis_id,
            name=process.name,
            monthly_hours=baseline.monthly_hours,
            monthly_cost=baseline.monthly_cost,
            cost_share=_share(baseline.monthly_cost, cost_total),
            cost_unknown_reason=COST_UNKNOWN_REASON if baseline.monthly_cost is None else None,
        )
        for process, baseline in analysed
    ]
    return PortfolioSummary(
        monthly_hours=sum((row.monthly_hours for row in rows), start=ZERO),
        monthly_cost=cost_total,
        analysed_count=len(rows),
        known_cost_count=len(known_costs),
        rows=tuple(sorted(rows, key=_largest_first)),
        not_analysed=tuple(
            NotAnalysed(process_id=p.process_id, name=p.name)
            for p in processes
            if p.baseline is None
        ),
    )


def _share(cost: Decimal | None, total: Decimal | None) -> Decimal | None:
    if cost is None or not total:
        return None
    return cost / total


def _largest_first(row: PortfolioRow) -> tuple[bool, Decimal, Decimal, str]:
    unknown = row.monthly_cost is None
    cost = ZERO if row.monthly_cost is None else row.monthly_cost
    return (unknown, -cost, -row.monthly_hours, row.name.casefold())
