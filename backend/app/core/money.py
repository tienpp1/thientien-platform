from decimal import Decimal
from typing import NewType

Vnd = NewType("Vnd", int)
MIN_VND = -(2**63)
MAX_VND = 2**63 - 1


def vnd(value: int) -> Vnd:
    """Validate an amount in whole đồng for a PostgreSQL BIGINT column."""
    if type(value) is not int:
        raise TypeError("VND amounts must be whole integers")
    if not MIN_VND <= value <= MAX_VND:
        raise OverflowError("VND amount exceeds the signed BIGINT range")
    return Vnd(value)


def safe_ratio(numerator: Decimal | int, denominator: Decimal | int | None) -> Decimal | None:
    """Return a decimal ratio (0.244 represents 24.4%). See §8.2 and E024."""
    if denominator is None or denominator == 0:
        return None
    return Decimal(numerator) / Decimal(denominator)
