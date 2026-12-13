"""§14 C018, C020. Mỗi bản ghi hoặc tên sản phẩm là một pytest item độc lập."""

from collections import UserDict
from collections.abc import Callable, Hashable, Iterator
from datetime import date
from itertools import combinations
from pathlib import Path
from typing import Any

import pytest
import yaml

from app.core.money import safe_ratio
from app.modules.quan_tri.classification.defaults import load_defaults
from app.modules.quan_tri.rules.engine import RuleEngine
from app.modules.quan_tri.rules.models import (
    Classification,
    GroupRule,
    KiotSpec,
    RuleConfig,
    RuleLine,
)
from app.modules.quan_tri.rules.reconciliation import (
    Cells,
    differences,
    facts,
    report_rows,
    roll_up,
    sales_summary,
    totals,
)
from app.modules.quan_tri.rules.workbooks import evaluate_workbooks

type Case = dict[str, Any]
KIOTS = {
    "DN_CU": KiotSpec(branch="DN", mode="FORCE_OLD"),
    "DN_MOI": KiotSpec(branch="DN", mode="FORCE_NEW"),
    **{key: KiotSpec(branch=key, mode="PER_ROW") for key in ("HN", "QN", "HCM")},
}
CONFIG = load_defaults()


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError(f"Trùng khóa YAML tại dòng {node.start_mark.line + 1}")
        return result


def build(case: Case) -> RuleEngine:
    return RuleEngine(
        RuleConfig.model_validate(CONFIG.model_dump() | case.get("config", {})),
        KIOTS,
        date.fromisoformat(case.get("report_date", "2026-12-10")),
        tuple(GroupRule.model_validate(item) for item in case.get("learned", [])),
    )


def line(raw: Case) -> RuleLine:
    return RuleLine.model_validate({"name": "Ghế"} | raw)


def classification(case: Case) -> None:
    assert set(case) <= {"id", "ref", "input", "config", "report_date", "learned", "expect"}
    engine = build(case)
    item = line(case["input"])
    result = engine.classify(item)
    assert result == engine.classify(item)
    assert result.rule_version == CONFIG.version and result.rule_ids
    actual = result.model_dump(mode="json")
    assert case["expect"] and set(case["expect"]) <= Classification.model_fields.keys()
    for key, expected in case["expect"].items():
        if key in ("warnings", "blocks"):
            assert isinstance(expected, list)
            assert sorted(actual[key]) == sorted(expected), case["ref"]
        else:
            assert type(actual[key]) is type(expected)
            assert actual[key] == expected, case["ref"]


def product_group(case: Case) -> None:
    result = build({}).classify(RuleLine(kiot="DN_MOI", code="X", name=case["id"]))
    assert result.product_group == case["expect"], case["ref"]
    assert ("PRODUCT_GROUP_PENDING" in result.warnings) == (case["expect"] == "PENDING")
    assert not result.blocks


def subtotals(case: Case) -> None:
    """Các bộ phân loại cũ có trọng số amount riêng, độc lập với cột tiền nguồn."""
    assert set(case) <= {"id", "ref", "by", "lines", "products", "totals", "total"}
    engine = build(case)
    products = [line(p) for p in case.get("products", [])]
    items = [line(row) for row in case["lines"]]
    results = engine.classify_batch(items, products)
    assert results == list(reversed(engine.classify_batch(items[::-1], products[::-1])))
    sums: dict[str, int] = {}
    for item, result in zip(items, results, strict=True):
        key = result.seller_name if case["by"] == "seller" else getattr(result, case["by"])
        assert isinstance(key, str)
        sums[key] = sums.get(key, 0) + item.amount
    assert sums == case["totals"]
    assert sum(sums.values()) == case["total"]


def division(case: Case) -> None:
    assert set(case) == {"id", "ref", "numerator", "denominator", "expect"}
    assert safe_ratio(case["numerator"], case["denominator"]) == case["expect"]


class ReadResults(UserDict[str, bool]):
    """Ghi nhận mọi lần truy vấn kết quả đọc workbook."""

    def __init__(self, results: dict[str, bool]) -> None:
        super().__init__(results)
        self.lookups: list[str] = []

    def __getitem__(self, name: str) -> bool:
        self.lookups.append(name)
        return super().__getitem__(name)


def workbooks(case: Case) -> None:
    assert set(case) == {"id", "ref", "names", "readable", "expect"}
    # Không có kết quả đọc cho file tạm hoặc file sau lỗi nghiêm trọng.
    reads = ReadResults(case["readable"])
    result = evaluate_workbooks(case["names"], reads)
    assert reads.lookups == [n for n in case["names"] if n in case["readable"]]
    assert {
        "accepted": list(result.accepted),
        "skipped": list(result.skipped),
        "blocked": result.blocked,
    } == case["expect"]
    assert result.blocks == (("C021",) if case["expect"]["blocked"] else ())


def cells(rows: list[list[Any]], width: int) -> Cells:
    result: Cells = {}
    for row in rows:
        key = tuple(row[:-1])
        assert len(key) == width and all(isinstance(k, str) and k for k in key)
        assert key not in result and type(row[-1]) is int
        result[key] = row[-1]
    assert result
    return result


def check_differences(expected: Cells, actual: Cells) -> None:
    assert expected == actual
    assert differences(expected, actual) == {}
    if len(expected) >= 2:
        first, second = list(expected)[:2]
        shifted = actual | {first: actual[first] - 1, second: actual[second] + 1}
        assert sum(shifted.values()) == sum(expected.values())
        assert differences(expected, shifted) == {
            key: (expected[key], shifted[key]) for key in (first, second)
        }
    for key, value in expected.items():
        missing = actual.copy()
        del missing[key]
        assert differences(expected, missing) == {key: (value, None)}
        assert differences(missing, expected) == {key: (None, value)}
        for delta in (1, -1):
            wrong = actual | {key: value + delta}
            assert differences(expected, wrong) == {key: (value, value + delta)}


def reconcile(case: Case) -> None:
    assert set(case) <= {"id", "ref", "lines", "total", "source_total", "views", "sales"}
    engine = build(case)
    items = [line(row) for row in case["lines"]]
    source = facts(items, engine.classify_batch(items))
    reverse = facts(items[::-1], engine.classify_batch(items[::-1]))
    assert source == reverse[::-1]
    kept = [x for x in items if x.source != "STOCK" or x.close_value != 0]
    assert [fact.line for fact in source] == kept
    columns = {"PURCHASE": "net_value", "STOCK": "close_value", "02a": "amount", "02b": "amount"}
    assert [fact.value for fact in source] == [getattr(x, columns[x.source]) for x in kept]
    assert type(case["total"]) is int
    assert totals(source, ()) == {(): case.get("source_total", case["total"])}
    rows = report_rows(source)
    check_differences({(): case["total"]}, totals(rows, ()))
    assert case["views"]
    for view in case["views"]:
        assert set(view) <= {"by", "cells", "wrong"}
        by = tuple(view["by"])
        assert by and len(set(by)) == len(by)
        expected = cells(view["cells"], len(by))
        actual = totals(rows, by)
        check_differences(expected, actual)
        assert totals(report_rows(reverse), by) == expected
        assert sum(expected.values()) == case["total"]
        # Con → cha, đối chiếu với tổng tính trực tiếp từ các dòng.
        for width in range(len(by)):
            for positions in combinations(range(len(by)), width):
                parent = tuple(by[i] for i in positions)
                assert roll_up(actual, positions) == totals(rows, parent)
        if "wrong" in view:
            wrong = cells(view["wrong"], len(by))
            assert sum(wrong.values()) == case["total"]
            for i, dim in enumerate(by):
                assert roll_up(wrong, (i,)) == totals(rows, (dim,))
            assert set(wrong) == set(expected)
            assert all(abs(wrong[k] - expected[k]) == 1 for k in expected)
            assert differences(actual, wrong) == {k: (expected[k], wrong[k]) for k in expected}
            assert differences(wrong, actual) == {k: (wrong[k], expected[k]) for k in expected}
    if "sales" in case:
        summary = sales_summary(source)
        assert summary == sales_summary(reverse)
        assert case["sales"] == {
            "company": list(summary.company),
            "branches": {branch: list(s) for branch, s in summary.branches.items()},
        }
        assert summary.company[2] == case["total"]
        for i, total in enumerate(summary.company):
            assert sum(s[i] for s in summary.branches.values()) == total
            check_differences(
                {(k,): v[i] for k, v in case["sales"]["branches"].items()},
                {(k,): v[i] for k, v in summary.branches.items()},
            )


RUNNERS: dict[str, Callable[[Case], None]] = {
    "rows": classification,
    "groups": product_group,
    "datasets": subtotals,
    "ratios": division,
    "workbooks": workbooks,
    "reconciliations": reconcile,
}


def entries(data: dict[str, list[Case]]) -> Iterator[tuple[str, Case]]:
    assert data.keys() == RUNNERS.keys()
    seen: set[str] = set()
    for section, cases in data.items():
        assert cases
        for case in cases:
            assert isinstance(case["ref"], str) and case["ref"].strip()
            if section == "groups":
                assert set(case) == {"names", "ref", "expect"} and case["names"]
                assert isinstance(case["names"], list)
                expanded = [
                    {"id": name, "expect": case["expect"], "ref": case["ref"]}
                    for name in case["names"]
                ]
            else:
                expanded = [case]
            for item in expanded:
                key = item["id"]
                assert isinstance(key, str) and key.strip() and key not in seen
                seen.add(key)
                yield section, item


DATA = yaml.load(Path(__file__).with_name("rule_cases.yaml").read_text(), Loader=UniqueLoader)
CASES = list(entries(DATA))


@pytest.mark.parametrize(("section", "case"), [pytest.param(s, c, id=c["id"]) for s, c in CASES])
def test_golden(section: str, case: Case) -> None:
    RUNNERS[section](case)


def test_c018_inventory() -> None:
    ids = {c["id"] for _, c in CASES}
    assert {f"E{i:03}" for i in range(1, 28)} <= ids
    assert len(ids) == sum(
        len(c["names"]) if s == "groups" else 1 for s, cases in DATA.items() for c in cases
    )
    assert len({yaml.safe_dump(r["input"]) for r in DATA["rows"]}) >= 120


def test_invalid_inventory_rejected() -> None:
    with pytest.raises(ValueError, match="Trùng khóa"):
        yaml.load("expect: {blocks: [C019], blocks: []}", Loader=UniqueLoader)
    with pytest.raises(AssertionError):
        list(entries(DATA | {"rows": DATA["rows"] * 2}))
    with pytest.raises(AssertionError):
        list(entries(DATA | {"unknown": [{}]}))


@pytest.mark.parametrize(
    "invalid", [{"typo": 0}, {"warnings": ["TEMP_CODE"]}, {"blocks": ["C073"]}]
)
def test_unmatched_expectation_rejected(invalid: Case) -> None:
    with pytest.raises(AssertionError):
        classification({"ref": "§6", "input": {"kiot": "DN_MOI", "code": "pk"}, "expect": invalid})
