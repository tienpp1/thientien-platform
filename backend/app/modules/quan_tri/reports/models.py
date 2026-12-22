"""§8.2-4. Dữ liệu chung cho trình duyệt và bản xuất."""

from calendar import monthrange
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel

from app.core.money import safe_ratio

from .snapshot import Colors

type Tone = Literal["green", "amber", "red", "neutral"]
type Unit = Literal["vnd", "ratio", "day"]


def color(value: Decimal | None, limits: Colors) -> Tone:
    """§8.4, §25.10. TODO(verify) Ngưỡng vàng suy từ mẫu."""
    if value is None:
        return "neutral"
    if value >= limits.green:
        return "green"
    return "amber" if value >= limits.amber else "red"


def display(value: Decimal | None, unit: Unit) -> str:
    """E024. Chỉ làm tròn tại biên hiển thị."""
    if value is None:
        return "" if unit == "day" else "—"
    if unit == "ratio":
        pct = (value * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return format(pct, "f").rstrip("0").rstrip(".").replace(".", ",") + "%"
    return f"{value.quantize(Decimal(1), rounding=ROUND_HALF_UP):,}".replace(",", ".")


class Metric(BaseModel):
    actual: Decimal
    plan: Decimal | None
    target: Decimal | None
    month: Decimal | None
    pace: Decimal | None
    variance: Decimal | None
    month_tone: Tone
    pace_tone: Tone


def metric(day: date, actual: int, plan: int | None, limits: Colors) -> Metric:
    """§8.2, E024. Tính trực tiếp tỷ lệ theo ngày trước khi làm tròn."""
    days = monthrange(day.year, day.month)[1]
    target = None if plan is None else Decimal(plan * day.day) / days
    month = safe_ratio(actual, plan)
    pace = safe_ratio(actual * days, None if plan is None else plan * day.day)
    return Metric(
        actual=Decimal(actual),
        plan=None if plan is None else Decimal(plan),
        target=target,
        variance=None if plan is None else Decimal(actual * days - plan * day.day) / days,
        month=month,
        pace=pace,
        month_tone=color(month, limits),
        pace_tone=color(pace, limits),
    )


class Progress(BaseModel):
    label: str
    completed: Metric
    forecast: Metric
    purchase: Metric


class Column(BaseModel):
    title: str
    unit: Unit
    highlight: bool = False


class Allocation(BaseModel):
    branch: str
    segment: Literal["BUY", "SALE"]
    target: Decimal
    assigned: Decimal
    difference: Decimal


class Issue(BaseModel):
    code: str
    summary: str
    impact: str
    action: str


class Row(BaseModel):
    caption: str | None = None
    label: str
    level: int
    values: list[Decimal | None]
    tones: list[Tone]


class Table(BaseModel):
    key: str
    title: str
    heading: str
    columns: list[Column]
    rows: list[Row]
    note: str = ""

    def add(self, label: str, level: int, limits: Colors, *cells: Decimal | int | None) -> None:
        """C022. Kiểm kiểu, số cột, giá trị và màu trước khi trả cho mọi kênh."""
        values = [Decimal(c) if c is not None else None for c in cells]
        tones: list[Tone] = [
            color(v, limits) if c.highlight else "neutral"
            for c, v in zip(self.columns, values, strict=True)
        ]
        self.rows.append(Row(label=label, level=level, values=values, tones=tones))


class Report(BaseModel):
    plan_source: str = ""
    run_id: int
    data_date: date
    report_date: date
    synced_at: str
    scope: str
    sources: list[str]
    demo: bool
    sample_day: date | None = None
    days: int
    elapsed: Decimal
    progress: list[Progress]
    tables: list[Table]
    warnings: list[str]
    issues: list[Issue]
    allocations: list[Allocation]
    blocked: list[str]
    can_publish: bool
    can_export: bool
    branches: dict[str, str]
    dates: list[date]
