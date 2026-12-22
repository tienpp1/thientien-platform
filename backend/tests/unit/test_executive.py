from datetime import date
from decimal import Decimal

import pytest

from app.core.errors import ApiError
from app.modules.quan_tri.executive.annual import Edit, Plan, change, split
from app.modules.quan_tri.executive.overview import closing
from app.modules.quan_tri.reports.models import display, metric
from app.modules.quan_tri.reports.snapshot import Colors


def test_closing_once_and_precision() -> None:
    assert closing(
        [(date(2024, 2, 29), 7), (date(2024, 2, 29), 8), (date(2024, 2, 10), 9)], 2024
    ) == {2: (date(2024, 2, 29), 8)}
    m = metric(date(2026, 12, 15), 0, 35100000000, Colors(amber=Decimal(".85"), green=Decimal("1")))
    assert display(m.target, "vnd") == "16.983.870.968"


def test_annual_distribution() -> None:
    assert sum(split(123456789, [2, 1, 3])) == 123456789
    base = Plan()
    result = change(base, [1, 2, 3], [Edit(field="sale", value=12345678901, basis=True)])
    assert sum(r[0] + r[1] for r in result.cells) == 12345678901
    assert len(result.cells) == 48 and all(len(r) == 4 for r in result.cells)
    assert all(sum(r) == 0 for i, r in enumerate(result.cells) if i % 12 > 2)
    with pytest.raises(ApiError):
        change(result, [2], [Edit(field="sale", month=1, value=100)])
    with pytest.raises(ApiError):
        change(
            base, [1], [Edit(field="sale", value=100), Edit(field="sale", branch="DN", value=200)]
        )
    assert base == Plan()


def test_sale_valuation_independent_catalogue_and_capital() -> None:
    from app.modules.quan_tri.executive.closing import value

    history = [(3, 100), (2, 170), (1, 55)]
    assert value(-3, -45, True, [61], history)[0] == -183
    assert value(3, 45, True, [], history)[0] is None
    assert value(3, 45, False, [11, 12], history)[0] is None
    assert value(3, 45, False, [], history)[0] == 100
    assert value(2, 45, False, [], history[1:])[0] == 170
    assert value(0, 45, False, [], [])[0] is None
    assert value(-2, -45, False, [], [])[0] == -45


def test_sheet_contract_checks_amounts_and_revision() -> None:
    from dataclasses import replace
    from uuid import uuid4

    from app.modules.quan_tri.executive.sync import Block, write_verified

    class Fake:
        def __init__(self) -> None:
            self.items: list[Block] = []

        writes = 0
        corrupt = False

        def kpi_revision(self) -> str:
            return "a"

        def find(self, marker: str) -> list[Block]:
            return self.items

        def replace(self, previous: Block | None, item: Block, kpi: str) -> None:
            assert self.items == ([previous] if previous else [])
            self.writes += 1
            self.items = [replace(item, totals=(1, 0, 0, 0)) if self.corrupt else item]

    sheet = Fake()
    key = uuid4()
    for rev in (1, 1, 2):
        write_verified(sheet, key, 2028, rev, "Thử", Plan(), "a")
    assert sheet.writes == 2
    with pytest.raises(ApiError):
        write_verified(sheet, key, 2028, 3, "Thử", Plan(), "b")
    sheet.corrupt = True
    with pytest.raises(ApiError):
        write_verified(sheet, key, 2028, 3, "Thử", Plan(), "a")
    sheet.items *= 2
    with pytest.raises(ApiError):
        write_verified(sheet, key, 2028, 4, "Thử", Plan(), "a")


def test_matrix_handles_missing_and_duplicates() -> None:
    from app.modules.quan_tri.business.plans import Budget
    from app.modules.quan_tri.executive.targets import parse_kpi

    budget = Budget(
        branch="DN", level="SELLER", segment="SALE", name="An", amount="12", previous=None
    )
    row = "Chi nhánh;Nhóm;Họ tên;2027-01\nDN;Sales;An;"
    args = (date(2027, 1, 1), {"DN": "Đà Nẵng"}, [budget])
    assert parse_kpi(row, *args, {})[0].amount is None
    assert parse_kpi(row + "0", *args, {})[0].amount == "0"
    with pytest.raises(ApiError):
        parse_kpi(row, args[0], args[1], [budget, budget], {})
    with pytest.raises(ApiError):
        parse_kpi(row + "1\nDN;Sales;An;4", *args, {})


def test_locked_selection_and_remembered_margins() -> None:
    from app.modules.quan_tri.executive.annual import unlocked

    assert unlocked(2025, date(2026, 1, 1)) == []
    assert unlocked(2026, date(2026, 12, 1)) == [12]
    with pytest.raises(ApiError):
        split(5, [0, 0])
    base = Plan()
    base.cells[0] = [100000000, 300000000, 150000000, 90000000]
    base.cells[1] = [1, 2, 3, 4]
    changed = change(
        base, [1], [Edit(branch="DN", month=1, field="cell", column=2, value=200000000)]
    )
    again = change(
        changed, [1], [Edit(branch="DN", month=1, field="cell", column=0, value=200000000)]
    )
    assert again.cells[0] == [200000000, 300000000, 400000000, 90000000]
    assert again.cells[1:] == base.cells[1:]
    with pytest.raises(ApiError):
        change(base, [1], [Edit(field="sale", value=2)])


def test_kpi_preview_distinguishes_locked_history_and_missing_people() -> None:
    from app.modules.quan_tri.business.plans import Target
    from app.modules.quan_tri.executive.targets import allocation_notice

    def entry(name: str, amount: str | None) -> Target:
        return Target(branch="DN", level="BUYER", segment="BUY", name=name, amount=amount)

    archived = entry("Kho kiểm", "51000000")
    person = entry("An", "0")
    restricted = {archived.key}
    notice = allocation_notice([archived, person], restricted, 50_000_000)
    assert notice and "Chưa giao 0/1" in notice and "1 dòng chỉ đối chiếu" in notice
    assert "+1.000.000 đ" in notice
    assert allocation_notice([person], set(), 0) is None
    blank = entry("An", None)
    notice = allocation_notice([blank], set(), 50_000_000)
    assert notice and "Chưa giao 1/1" in notice and "Chưa đủ" in notice and "-50" not in notice
    notice = allocation_notice([archived], restricted, 51_000_000)
    assert notice and "Chưa có người" in notice and "0/0" not in notice
