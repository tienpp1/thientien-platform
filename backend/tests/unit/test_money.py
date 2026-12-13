from decimal import Decimal

import pytest

from app.core.money import MAX_VND, MIN_VND, safe_ratio, vnd


@pytest.mark.parametrize("value", [MIN_VND, -1, 0, 5_634_193_548, MAX_VND])
def test_vnd_preserves_whole_signed_amounts(value: int) -> None:
    assert vnd(value) == value


@pytest.mark.parametrize("value", [MIN_VND - 1, MAX_VND + 1])
def test_vnd_requires_bigint_range(value: int) -> None:
    with pytest.raises(OverflowError):
        vnd(value)


def test_vnd_rejects_non_integer_amounts() -> None:
    with pytest.raises(TypeError):
        vnd(1.5)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        vnd(True)


def test_safe_ratio_uses_decimal() -> None:
    assert isinstance(safe_ratio(1, 3), Decimal)
    assert safe_ratio(244, 1000) == Decimal("0.244")
    assert safe_ratio(Decimal("-0.6"), Decimal("2.5")) == Decimal("-0.24")
    assert safe_ratio(0, 3) == Decimal(0)


@pytest.mark.parametrize("denominator", [0, Decimal("0.00"), None])
def test_safe_ratio_has_no_value_for_zero_or_missing_denominator(
    denominator: Decimal | int | None,
) -> None:
    assert safe_ratio(1, denominator) is None
