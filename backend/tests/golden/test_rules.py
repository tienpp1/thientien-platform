"""§14 C018, C020. Đối chiếu trực tiếp dữ kiện cố định, độc lập với YAML cấu hình."""

from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.core.money import safe_ratio
from app.modules.quan_tri.classification.defaults import load_defaults
from app.modules.quan_tri.rules.engine import RuleEngine
from app.modules.quan_tri.rules.models import GroupRule, KiotSpec, RuleConfig, RuleLine

CASES = yaml.safe_load(Path(__file__).with_name("rule_cases.yaml").read_text())
ROWS = CASES["rows"]
DATASETS = CASES["datasets"]
RATIOS = CASES["ratios"]
NAMES = [
    (name, group["expect"], group["ref"]) for group in CASES["groups"] for name in group["names"]
]
KIOTS = {
    "DN_CU": KiotSpec(branch="DN", mode="FORCE_OLD"),
    "DN_MOI": KiotSpec(branch="DN", mode="FORCE_NEW"),
    **{key: KiotSpec(branch=key, mode="PER_ROW") for key in ("HN", "QN", "HCM")},
}
CONFIG = load_defaults()


def build(case: dict[str, Any]) -> RuleEngine:
    return RuleEngine(
        RuleConfig.model_validate(CONFIG.model_dump() | case.get("config", {})),
        KIOTS,
        date.fromisoformat(case.get("report_date", "2026-12-10")),
        tuple(GroupRule.model_validate(item) for item in case.get("learned", [])),
    )


def line(raw: dict[str, Any]) -> RuleLine:
    return RuleLine.model_validate({"name": "Ghế"} | raw)


def test_c018_inventory() -> None:
    all_cases = ROWS + DATASETS + RATIOS
    ids = [case["id"] for case in all_cases]
    assert len(ids) == len(set(ids))
    assert {f"E{i:03}" for i in range(1, 26)} <= set(ids)
    assert all(case["ref"] for case in all_cases)
    assert len({yaml.safe_dump(case) for case in [r["input"] for r in ROWS]}) >= 120
    assert len({name for name, _, _ in NAMES}) == len(NAMES)


@pytest.mark.parametrize("case", ROWS, ids=[r["id"] for r in ROWS])
def test_classification(case: dict[str, Any]) -> None:
    engine = build(case)
    item = line(case["input"])
    result = engine.classify(item)
    assert result == engine.classify(item)
    assert result.rule_version == CONFIG.version and result.rule_ids
    actual = result.model_dump(mode="json")
    for key, expected in case["expect"].items():
        if key in ("warnings", "blocks"):
            assert sorted(actual[key]) == sorted(expected), case["ref"]
        else:
            assert actual[key] == expected, case["ref"]


@pytest.mark.parametrize(("name", "expected", "ref"), NAMES, ids=[n for n, _, _ in NAMES])
def test_product_group(name: str, expected: str, ref: str) -> None:
    result = build({}).classify(RuleLine(kiot="DN_MOI", code="X", name=name))
    assert result.product_group == expected, ref
    assert ("PRODUCT_GROUP_PENDING" in result.warnings) == (expected == "PENDING")
    assert not result.blocks


@pytest.mark.parametrize("case", DATASETS, ids=[r["id"] for r in DATASETS])
def test_subtotals(case: dict[str, Any]) -> None:
    engine = build(case)
    products = [line(p) for p in case.get("products", [])]
    items = [line(row) for row in case["lines"]]
    results = engine.classify_batch(items, products)
    assert results == list(reversed(engine.classify_batch(items[::-1], products)))
    subtotals: dict[str, int] = {}
    for item, result in zip(items, results, strict=True):
        key = result.seller_name if case["by"] == "seller" else getattr(result, case["by"])
        assert isinstance(key, str)
        subtotals[key] = subtotals.get(key, 0) + item.amount
    assert subtotals == case["totals"]
    assert sum(subtotals.values()) == case["total"]


@pytest.mark.parametrize("case", RATIOS, ids=[r["id"] for r in RATIOS])
def test_division(case: dict[str, Any]) -> None:
    assert safe_ratio(case["numerator"], case["denominator"]) == case["expect"]
