from datetime import date
from decimal import Decimal

import pytest

from app.modules.quan_tri.reports.models import color, display, metric
from app.modules.quan_tri.reports.snapshot import Colors

LIMITS = Colors(amber=Decimal("0.85"), green=Decimal(1))


@pytest.mark.parametrize(
    ("value", "tone"),
    [
        ("0.849999", "red"),
        ("0.85", "amber"),
        ("0.850001", "amber"),
        ("0.999999", "amber"),
        ("1", "green"),
        ("1.000001", "green"),
    ],
)
def test_thresholds(value: str, tone: str) -> None:
    assert color(Decimal(value), LIMITS) == tone


@pytest.mark.parametrize(
    ("day", "days"),
    [
        (date(2024, 2, 10), 29),
        (date(2026, 2, 28), 28),
        (date(2026, 11, 30), 30),
        (date(2026, 12, 10), 31),
    ],
)
def test_calendar(day: date, days: int) -> None:
    plan = 17466000000
    m = metric(day, 999, plan, LIMITS)
    assert m.target == Decimal(plan * day.day) / days
    assert m.pace == Decimal(999 * days) / (plan * day.day)
    assert m.month == Decimal(999) / plan
    if day.month == 12:
        assert display(m.target, "vnd") == "5.634.193.548"
    for target in (None, 0):
        m = metric(day, 2**60 + 1, target, LIMITS)
        assert m.actual == 2**60 + 1
        assert m.month is m.pace is None
        assert m.pace_tone == m.month_tone == "neutral"
    assert display(None, "day") == ""
    assert display(None, "ratio") == "—"
    assert display(Decimal("0.244"), "ratio") == "24,4%"


def test_complete_groups_and_gap() -> None:
    from app.modules.quan_tri.reports.ceo import Period
    from app.modules.quan_tri.reports.inventory import inventory
    from app.modules.quan_tri.reports.snapshot import Options, Part, Stock
    from app.modules.quan_tri.rules.models import GROUP_NAMES

    d = date(2026, 12, 2)
    data = Part(
        branch="A",
        source="excel",
        history={},
        capture=True,
        groups=True,
        include_internal=False,
        options=Options(version=1, color_thresholds=LIMITS, show_stock_sales_forecast=False),
    )
    period = Period(d, {"A": data}, {"A": "Một"}, "Một", {}, True)
    values = [
        ("A", Stock("OLD", "Không xác định", "Đồ gia dụng", "G1", 15, 0)),
        ("A", Stock("NEW", "Hàng mới", "Hàng mới", "G3", -2, 0)),
    ]
    groups = inventory(period, {d: values}, set())[-1]
    assert groups.rows[0].values == [13, None]
    assert "Chưa có bản phát hành" in groups.note and "Thiếu bản chụp" not in groups.note
    prior = date(2026, 12, 1)
    data.history[prior] = 1
    gap = inventory(period, {d: values}, set())[-1]
    assert "Thiếu bản chụp tồn ngày 01/12" in gap.note
    restricted = inventory(period, {d: values, prior: values}, {prior})
    assert "Chưa phát hành bảng nhóm ngày 01/12" in restricted[-1].note
    assert "Thiếu bản chụp" not in restricted[-1].note
    assert restricted[-1].rows[0].values == [13, None]
    assert restricted[0].rows[0].values == [13, 13]
    for code in ("G1", "G2", "G3", "G4"):
        assert [r.label for r in groups.rows].count(GROUP_NAMES[code]) == 2
    assert sum(v.values[0] or 0 for v in groups.rows if v.level == 3) == 13


def test_branch_plan_differs_from_staff_allocation() -> None:
    from app.modules.quan_tri.reports.ceo import plan_warnings

    plans = {
        ("A", "BRANCH", "BUY_OLD", ""): 50,
        ("A", "BRANCH", "SALE_OLD", ""): 40,
        ("A", "BRANCH", "SALE_NEW", ""): 60,
        ("A", "SELLER", "SALE", "Một"): 60,
        ("A", "SELLER", "SALE", "Hai"): 40,
        ("A", "BUYER", "BUY", "Ba"): 50,
    }
    assert not plan_warnings(plans, {"A": "Miền Bắc"})
    plans["A", "SELLER", "SALE", "Hai"] -= 1
    plans["A", "BUYER", "BUY", "Ba"] += 1
    assert not plan_warnings(plans, {"B": "Miền Nam"})
    alerts = plan_warnings(plans, {"A": "Miền Bắc"})
    assert len(alerts) == 1 and "bán" in alerts[0] and "mua cũ" in alerts[0]


def test_gap_vs_exact_daily_target() -> None:
    day = date(2026, 12, 10)
    for actual, expected in [(10887256770, "-2.215.392.449"), (11455912670, "-1.646.736.549")]:
        value = metric(day, actual, 40618212579, LIMITS)
        assert display(value.variance, "vnd") == expected
    assert metric(day, 3, None, LIMITS).variance is None
    assert metric(day, 45, 124, LIMITS).variance == 5
    assert metric(day, 40, 124, LIMITS).variance == 0


def test_allocations_preserve_monthly_scope_and_sign() -> None:
    from app.modules.quan_tri.reports.ceo import allocations

    rows = allocations(
        {
            ("A", "BRANCH", "BUY_NEW", ""): 555,
            ("A", "BRANCH", "BUY_OLD", ""): 60,
            ("A", "BUYER", "BUY", "Hà"): 59,
            ("A", "BRANCH", "SALE_NEW", ""): 70,
            ("A", "BRANCH", "SALE_OLD", ""): 30,
            ("A", "SELLER", "SALE", "Bình"): 101,
            ("B", "SELLER", "SALE", "Trà"): 999,
            ("B", "BRANCH", "SALE_OLD", ""): 10,
        },
        {"A": "Một", "B": "Hai"},
    )
    assert [(r.branch, r.segment, r.target, r.assigned, r.difference) for r in rows] == [
        ("Một", "SALE", Decimal(100), Decimal(101), Decimal(1)),
        ("Một", "BUY", Decimal(60), Decimal(59), Decimal(-1)),
    ]


@pytest.mark.parametrize(
    ("actual", "tone"),
    [
        (0, "red"),
        (8499, "red"),
        (8500, "amber"),
        (8501, "amber"),
        (9999, "amber"),
        (10000, "green"),
        (10001, "green"),
        (21000, "green"),
    ],
)
def test_daily_pace_without_rounding(actual: int, tone: str) -> None:
    progress = metric(date(2026, 12, 1), actual, 310000, LIMITS)
    assert progress.month_tone == "red" and progress.pace_tone == tone
    assert progress.pace == Decimal(actual) / 10000
    assert progress.variance == actual - 10000


def test_partial_targets_are_local_to_each_branch_and_kind() -> None:
    from app.modules.quan_tri.reports.ceo import Period
    from app.modules.quan_tri.reports.snapshot import Options, Part

    def part(branch: str) -> Part:
        return Part(
            branch=branch,
            source="demo",
            history={},
            capture=True,
            groups=True,
            include_internal=False,
            options=Options(version=1, color_thresholds=LIMITS, show_stock_sales_forecast=False),
        )

    targets = {
        ("A", "BRANCH", "SALE_NEW", ""): 0,
        ("A", "BRANCH", "SALE_OLD", ""): 100,
        ("B", "BRANCH", "BUY_OLD", ""): 55,
    }
    period = Period(
        date(2026, 12, 3),
        {k: part(k) for k in "AB"},
        {"A": "Một", "B": "Hai"},
        "Cả hai",
        targets,
        True,
    )
    (total, one, two), tables = period.tables()
    assert total.completed.plan is two.completed.month is two.purchase.pace is None
    assert one.completed.plan == 100 and one.completed.month == one.completed.pace == 0
    assert tables[0].rows[7].values[0] == 0 and tables[0].rows[7].values[-1] is None
    assert tables[0].rows[-1].values[0] == 55 and tables[0].rows[-1].values[-1] == 0
