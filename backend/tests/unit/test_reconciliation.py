from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from app.modules.quan_tri.classification.defaults import load_defaults
from app.modules.quan_tri.rules.engine import RuleEngine
from app.modules.quan_tri.rules.models import KiotSpec, RuleLine
from app.modules.quan_tri.rules.prices import Price, PriceIndex
from app.modules.quan_tri.rules.reconciliation import (
    differences,
    facts,
    report_rows,
    sales_summary,
    totals,
)
from app.modules.quan_tri.rules.workbooks import evaluate_workbooks

ENGINE = RuleEngine(
    load_defaults(),
    {
        "old": KiotSpec(branch="DN", mode="FORCE_OLD"),
        "new": KiotSpec(branch="DN", mode="FORCE_NEW"),
    },
    date(2026, 12, 10),
)


def test_price_lookup_never_loses_sale_or_changes_amount() -> None:
    prices = PriceIndex(
        [
            Price(kiot="old", code="X1", base_price=300, cost=25, has_image=True),
            Price(kiot="new", code="X1", base_price=400, cost=None, has_image=False),
            Price(kiot="new", code="B", base_price=1, cost=3, has_image=True),
            Price(kiot="new", code="B", base_price=2, cost=3, has_image=True),
        ]
    )
    assert prices.lookup("old", " x1 ").base_price == 300
    assert prices.lookup("new", "X1").base_price == 400
    rows = [
        RuleLine(kiot="old", code="X1", name="Ghế", source="02a", amount=2**53 + 1),
        RuleLine(kiot="new", code="X1", name="Ghế", source="02b", amount=0),
        RuleLine(kiot="new", code="X10", name="Ghế", source="02a", amount=-(2**53)),
        RuleLine(kiot="new", code="B", name="Ghế", source="02b", amount=5),
    ]
    results = ENGINE.classify_batch(rows, prices=prices)
    assert [set(r.warnings) for r in results] == [
        {"BUYER_UNKNOWN"},
        {"COST_MISSING", "NO_IMAGE"},
        {"PRICE_NOT_FOUND"},
        {"DUPLICATE_CODE_PRICE"},
    ]
    source = facts(rows, results)
    assert [r.value for r in source] == [2**53 + 1, 0, -(2**53), 5]
    assert totals(source, ("kiot",)) == {("old",): 2**53 + 1, ("new",): 5 - 2**53}
    summary = sales_summary(source)
    assert summary.company == (1, 5, 6)
    assert all(type(amount) is int for amount in summary.company)


@pytest.mark.parametrize(
    "field", ["gross_value", "return_value", "net_value", "amount", "close_value"]
)
def test_no_float_amounts(field: str) -> None:
    with pytest.raises(ValidationError):
        RuleLine.model_validate({"kiot": "old", "code": "X", field: 1.0})


def test_invalid_money_in_cells() -> None:
    bad: Any = 1.0
    with pytest.raises(TypeError):
        differences({(): 1}, {(): bad})
    with pytest.raises(TypeError):
        differences({(): bad}, {(): 1})


def test_purchase_requires_net_even_if_gross_available() -> None:
    row = RuleLine(
        kiot="old",
        code="X",
        source="PURCHASE",
        gross_value=12,
        return_value=3,
        amount=4,
        close_value=2,
    )
    with pytest.raises(ValueError, match="net_value"):
        facts([row], [ENGINE.classify(row)])
    internal = row.model_copy(update={"net_value": 9, "is_internal": True})
    source = facts([internal], [ENGINE.classify(internal)])
    assert totals(source, ()) == {(): 9}
    assert report_rows(source) == ()
    assert report_rows(source, internal_purchase_in_thu_mua=True) == source


def test_dimensions_and_row_counts_are_checked() -> None:
    row = RuleLine(kiot="old", code="X", source="02b", amount=5)
    with pytest.raises(ValueError):
        facts([row], [])
    with pytest.raises(ValueError):
        facts([row], [ENGINE.classify(row)] * 2)
    with pytest.raises(ValueError):
        totals(facts([row], [ENGINE.classify(row)]), ("typo",))
    with pytest.raises(ValueError):
        facts([RuleLine(kiot="old", code="X", source="PRODUCT")], [ENGINE.classify(row)])


@pytest.mark.parametrize("source", ["02a", "02b", "STOCK"])
def test_missing_source_amount_is_not_zero(source: str) -> None:
    row = RuleLine.model_validate({"kiot": "old", "source": source, "code": "X"})
    with pytest.raises(ValueError, match="C001"):
        facts([row], [ENGINE.classify(row)])


def test_unreadable_workbook_without_result_blocks_entire_batch() -> None:
    batch = evaluate_workbooks(
        ["input/~$draft.xlsx", "first.xlsx", "absent.xlsx"], {"first.xlsx": True}
    )
    assert batch.skipped == ("input/~$draft.xlsx",)
    assert batch.accepted == ()
    assert batch.blocked == "absent.xlsx"
    assert batch.blocks == ("C021",)
