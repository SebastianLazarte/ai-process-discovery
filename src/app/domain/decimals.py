"""Decimal helpers.

Calculations keep full ``Decimal`` precision. Rounding happens only when a value
is presented (API response, blueprint), through the ``present_*`` functions.
"""

from collections.abc import Sequence
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal

from app.domain.errors import DomainValidationError

ZERO = Decimal(0)
ONE = Decimal(1)

_CENTS = Decimal("0.01")
_TENTHS = Decimal("0.1")
_SHARE_UNIT = Decimal("0.0001")


def to_decimal(value: object, field: str) -> Decimal:
    """Coerce ints and numeric strings to Decimal. Floats are rejected on purpose."""
    if isinstance(value, bool):
        raise DomainValidationError(field, "must be a number, not a boolean")
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, int):
        result = Decimal(value)
    elif isinstance(value, str):
        try:
            result = Decimal(value)
        except ArithmeticError as exc:
            raise DomainValidationError(field, f"invalid number {value!r}") from exc
    else:
        raise DomainValidationError(
            field, f"must be Decimal, int or numeric string, got {type(value).__name__}"
        )
    if not result.is_finite():
        raise DomainValidationError(field, "must be a finite number")
    return result


def present_money(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


def present_hours(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


def present_ratio(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


def present_score(value: Decimal) -> Decimal:
    return value.quantize(_TENTHS, rounding=ROUND_HALF_UP)


def present_shares(shares: Sequence[Decimal]) -> tuple[Decimal, ...]:
    """Round the shares of one whole to four places so they still add up to exactly 1.

    Largest remainder method: each share is rounded down, then the units missing to reach 1
    go to the shares that lost the most, the earliest first on a tie. ``shares`` must be the
    parts of one whole, as ``summarise_portfolio`` gives them.
    """
    if not shares:
        return ()
    floors = [share.quantize(_SHARE_UNIT, rounding=ROUND_FLOOR) for share in shares]
    missing = int((ONE - sum(floors, start=ZERO)) / _SHARE_UNIT)
    by_remainder = sorted(range(len(shares)), key=lambda i: floors[i] - shares[i])
    for index in by_remainder[:missing]:
        floors[index] += _SHARE_UNIT
    return tuple(floors)
