"""RS-111: the portfolio summary, from the latest analysis of each process (PDR 004).

Equivalence partitions of a process: analysed with a known cost, analysed with an unknown
cost, and not analysed. The cost total and the shares hold only the known costs.
"""

from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from app.domain.decimals import present_shares
from app.domain.portfolio import (
    COST_UNKNOWN_REASON,
    Baseline,
    PortfolioProcess,
    summarise_portfolio,
)


def _analysed(name: str, hours: str, cost: str | None) -> PortfolioProcess:
    return PortfolioProcess(
        process_id=uuid4(),
        name=name,
        baseline=Baseline(
            analysis_id=uuid4(),
            monthly_hours=Decimal(hours),
            monthly_cost=None if cost is None else Decimal(cost),
        ),
    )


def _not_analysed(name: str) -> PortfolioProcess:
    return PortfolioProcess(process_id=uuid4(), name=name, baseline=None)


WARRANTY = _analysed("Warranty claims", "112.00", "5600.00")
ORDERS = _analysed("Order intake", "86.50", "3460.00")
ZONING = _analysed("Zoning design", "40.00", None)
ONBOARDING = _not_analysed("Supplier onboarding")
EXAMPLE = [ZONING, ONBOARDING, ORDERS, WARRANTY]


@pytest.mark.req("RS-111", criterion=1)
def test_the_hours_total_is_the_sum_of_the_rows() -> None:
    summary = summarise_portfolio([WARRANTY, ORDERS, ZONING])
    assert summary.monthly_hours == Decimal("238.50")
    assert summary.monthly_hours == sum(row.monthly_hours for row in summary.rows)


@pytest.mark.req("RS-111", criterion=1)
def test_the_cost_total_is_the_sum_of_the_known_rows() -> None:
    summary = summarise_portfolio([WARRANTY, ORDERS])
    assert summary.monthly_cost == Decimal("9060.00")


@pytest.mark.req("RS-111", criterion=1)
def test_totals_keep_every_digit_of_the_rows() -> None:
    summary = summarise_portfolio(
        [_analysed("A", "0.005", "0.005"), _analysed("B", "0.005", "0.005")]
    )
    assert summary.monthly_hours == Decimal("0.010")
    assert summary.monthly_cost == Decimal("0.010")


@pytest.mark.req("RS-111", criterion=1)
def test_counts_say_how_many_were_analysed_and_have_a_known_cost() -> None:
    summary = summarise_portfolio([WARRANTY, ORDERS])
    assert (summary.analysed_count, summary.known_cost_count) == (2, 2)


@pytest.mark.req("RS-111", criterion=2)
def test_an_unknown_cost_stays_out_of_the_cost_total_and_its_count() -> None:
    summary = summarise_portfolio(EXAMPLE)
    assert summary.monthly_cost == Decimal("9060.00")
    assert (summary.analysed_count, summary.known_cost_count) == (3, 2)


@pytest.mark.req("RS-111", criterion=2)
def test_an_unknown_cost_row_has_no_share_and_says_why() -> None:
    row = summarise_portfolio(EXAMPLE).rows[-1]
    assert (row.name, row.monthly_cost, row.cost_share) == ("Zoning design", None, None)
    assert row.cost_unknown_reason == COST_UNKNOWN_REASON


@pytest.mark.req("RS-111", criterion=2)
def test_an_unknown_cost_row_still_counts_its_hours() -> None:
    summary = summarise_portfolio([ZONING])
    assert summary.monthly_hours == Decimal("40.00")
    assert summary.rows[0].monthly_hours == Decimal("40.00")


@pytest.mark.req("RS-111", criterion=2)
def test_with_every_cost_unknown_the_cost_total_is_unknown_not_zero() -> None:
    summary = summarise_portfolio([ZONING, _analysed("Other", "1", None)])
    assert summary.monthly_cost is None
    assert summary.known_cost_count == 0


@pytest.mark.req("RS-111", criterion=2)
def test_a_known_cost_row_has_no_unknown_reason() -> None:
    assert summarise_portfolio([WARRANTY]).rows[0].cost_unknown_reason is None


@pytest.mark.req("RS-111", criterion=3)
def test_rows_are_ordered_by_monthly_cost_from_the_largest_with_unknown_costs_last() -> None:
    names = [row.name for row in summarise_portfolio(EXAMPLE).rows]
    assert names == ["Warranty claims", "Order intake", "Zoning design"]


@pytest.mark.req("RS-111", criterion=3)
def test_unknown_costs_are_ordered_by_hours_from_the_largest() -> None:
    small, large = _analysed("Small", "1", None), _analysed("Large", "9", None)
    names = [row.name for row in summarise_portfolio([small, WARRANTY, large]).rows]
    assert names == ["Warranty claims", "Large", "Small"]


@pytest.mark.req("RS-111", criterion=3)
def test_equal_costs_are_ordered_by_name() -> None:
    names = [
        row.name
        for row in summarise_portfolio(
            [_analysed("b", "1", "10"), _analysed("A", "1", "10"), _analysed("c", "1", "10")]
        ).rows
    ]
    assert names == ["A", "b", "c"]


@pytest.mark.req("RS-111", criterion=3)
def test_each_share_is_the_row_cost_over_the_known_total() -> None:
    shares = [row.cost_share for row in summarise_portfolio(EXAMPLE).rows]
    assert shares[0] == Decimal("5600.00") / Decimal("9060.00")
    assert shares[1] == Decimal("3460.00") / Decimal("9060.00")


def _known_shares(*processes: PortfolioProcess) -> list[Decimal]:
    shares = [row.cost_share for row in summarise_portfolio(list(processes)).rows]
    return [share for share in shares if share is not None]


@pytest.mark.req("RS-111", criterion=3)
def test_the_shares_of_the_known_rows_add_up_to_one() -> None:
    shares = _known_shares(*(_analysed(name, "1", "1") for name in "ABC"), ZONING)
    assert len(shares) == 3
    assert abs(sum(shares) - 1) < Decimal("1e-25")


@pytest.mark.req("RS-111", criterion=3)
def test_presented_shares_add_up_to_exactly_one() -> None:
    shares = _known_shares(*(_analysed(name, "1", "1") for name in "ABC"))
    assert present_shares(shares) == (Decimal("0.3334"), Decimal("0.3333"), Decimal("0.3333"))


@pytest.mark.req("RS-111", criterion=3)
def test_presenting_shares_rounds_the_largest_remainders_up() -> None:
    shares = [Decimal("0.61811"), Decimal("0.38189") - Decimal("0.00005"), Decimal("0.00005")]
    assert present_shares(shares) == (Decimal("0.6181"), Decimal("0.3818"), Decimal("0.0001"))


@pytest.mark.req("RS-111", criterion=3)
def test_presenting_exact_shares_changes_nothing() -> None:
    shares = [Decimal("0.5"), Decimal("0.25"), Decimal("0.25")]
    assert present_shares(shares) == (Decimal("0.5000"), Decimal("0.2500"), Decimal("0.2500"))


def test_presenting_no_shares_gives_none() -> None:
    assert present_shares([]) == ()


@pytest.mark.req("RS-111", criterion=3)
def test_a_known_cost_of_zero_beside_others_has_a_share_of_zero() -> None:
    free = _analysed("Free", "1", "0")
    rows = summarise_portfolio([free, WARRANTY]).rows
    assert [(row.name, row.cost_share) for row in rows] == [
        ("Warranty claims", Decimal(1)),
        ("Free", Decimal(0)),
    ]


@pytest.mark.req("RS-111", criterion=3)
def test_with_a_known_total_of_zero_no_row_has_a_share() -> None:
    rows = summarise_portfolio([_analysed("Free", "1", "0"), ZONING]).rows
    assert [row.cost_share for row in rows] == [None, None]


@pytest.mark.req("RS-111", criterion=4)
def test_a_process_with_no_analysis_is_listed_as_not_analysed() -> None:
    summary = summarise_portfolio(EXAMPLE)
    assert [(p.process_id, p.name) for p in summary.not_analysed] == [
        (ONBOARDING.process_id, "Supplier onboarding")
    ]


@pytest.mark.req("RS-111", criterion=4)
def test_a_process_with_no_analysis_counts_in_no_total() -> None:
    with_it = summarise_portfolio(EXAMPLE)
    without_it = summarise_portfolio([ZONING, ORDERS, WARRANTY])
    assert (with_it.monthly_hours, with_it.monthly_cost) == (
        without_it.monthly_hours,
        without_it.monthly_cost,
    )
    assert (with_it.analysed_count, with_it.known_cost_count) == (3, 2)
    assert ONBOARDING.process_id not in {row.process_id for row in with_it.rows}


@pytest.mark.req("RS-111", criterion=4)
def test_with_no_analysis_at_all_the_hours_are_zero_and_the_cost_unknown() -> None:
    summary = summarise_portfolio([ONBOARDING])
    assert (summary.monthly_hours, summary.monthly_cost, summary.rows) == (Decimal(0), None, ())


def test_processes_not_analysed_keep_the_order_they_came_in() -> None:
    first, second = _not_analysed("Zeta"), _not_analysed("Alpha")
    names = [p.name for p in summarise_portfolio([first, WARRANTY, second]).not_analysed]
    assert names == ["Zeta", "Alpha"]


def test_a_row_points_at_its_process_and_its_latest_analysis() -> None:
    row = summarise_portfolio([WARRANTY]).rows[0]
    assert WARRANTY.baseline is not None
    assert (row.process_id, row.analysis_id) == (WARRANTY.process_id, WARRANTY.baseline.analysis_id)


def test_an_empty_portfolio_has_nothing() -> None:
    summary = summarise_portfolio([])
    assert summary.rows == summary.not_analysed == ()
    assert (summary.analysed_count, summary.known_cost_count) == (0, 0)


def test_ids_are_kept_as_given() -> None:
    process_id = UUID(int=7)
    process = PortfolioProcess(process_id=process_id, name="P", baseline=None)
    assert summarise_portfolio([process]).not_analysed[0].process_id == process_id
