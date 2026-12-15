"""HTTP contract of the portfolio overview on Home (PDR 004, RS-112).

Every figure comes from the domain: the client prints them and computes nothing. Nothing here
comes from the LLM.
"""

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class _Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PortfolioRowOut(_Schema):
    process_id: UUID
    analysis_id: UUID = Field(description="The latest analysis of the process.")
    name: str
    monthly_hours: Decimal
    monthly_cost: Decimal | None = Field(description="None when the hourly cost was not set.")
    cost_share: Decimal | None = Field(
        description="Share of the known monthly cost, from 0 to 1. The known shares add up "
        "to exactly 1. None when the cost is unknown or the known total is 0."
    )
    cost_unknown_reason: str | None


class NotAnalysedOut(_Schema):
    process_id: UUID
    name: str


class PortfolioRead(_Schema):
    monthly_hours: Decimal = Field(description="Sum of the hours of every analysed process.")
    monthly_cost: Decimal | None = Field(
        description="Sum of the known monthly costs. None when no cost is known."
    )
    analysed_count: int
    known_cost_count: int
    rows: list[PortfolioRowOut] = Field(
        description="One per analysed process, from the largest monthly cost, unknown last."
    )
    not_analysed: list[NotAnalysedOut]
