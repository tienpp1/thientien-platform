"""Tổng quan §4, Word 3.10. Một lần chốt mỗi tháng, giữ tồn và đơn chờ cuối."""

from calendar import monthrange
from collections.abc import Iterable
from datetime import date
from decimal import Decimal

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.platform.models import Branch
from app.platform.permissions.policy import AuthContext, scope_filter

from ..pipeline import tables as t
from ..reports.ceo import Period, Plans
from ..reports.models import Progress
from ..reports.repository import blocked, can_read, releases
from ..reports.snapshot import Part


def closing(rows: Iterable[tuple[date, int]], year: int) -> dict[int, tuple[date, int]]:
    chosen: dict[int, tuple[date, int]] = {}
    for day, run in rows:
        if day.year == year:
            chosen[day.month] = max((day, run), chosen.get(day.month, (date.min, 0)))
    return dict(sorted(chosen.items()))


class Close(BaseModel):
    day: date
    run: int
    branch: str
    progress: Progress
    stock: Decimal | None
    pending: Decimal
    daily: Decimal
    full: bool
    source: str


class YearMetric(BaseModel):
    actual: Decimal
    target: Decimal | None
    variance: Decimal | None
    pace: Decimal | None


class YearResult(BaseModel):
    branch: str
    completed: YearMetric
    purchase: YearMetric


class ExecutiveOverview(BaseModel):
    totals: list[YearResult]
    years: list[int]
    year: int
    branches: dict[str, str]
    rows: list[Close]
    blocked: list[str]


def overview(
    db: Session, ctx: AuthContext, year: int | None = None, branch: str | None = None
) -> ExecutiveOverview:
    if not can_read(ctx):
        raise ApiError(403, "SCOPE", "Bạn không có quyền xem tổng quan.")
    available = releases(db, ctx)
    if not available:
        raise ApiError(404, "EMPTY", "Chưa có báo cáo hợp lệ.")
    years = sorted({r.data_date.year for r in available}, reverse=True)
    year = year or years[0]
    dates = closing(((r.data_date, r.id) for r in available), year)
    p = t.part.c
    ids = [i for _, i in dates.values()]
    guard = scope_filter(ctx, "purchase", branch=p.branch_code, kiot=p.kiot_code)
    plan = ctx.allows("quan_tri", "see_plan") and ctx.scope.kiot_codes is None
    branches = {
        b.code: b.name
        for b in db.scalars(
            select(Branch)
            .where(
                Branch.code.in_(
                    select(p.branch_code).where(guard, p.section == "detail", p.run_id.in_(ids))
                )
            )
            .order_by(Branch.sort_order)
        )
    }
    if branch:
        if branch not in branches:
            raise ApiError(403, "SCOPE", "Chi nhánh ngoài phạm vi.")
        branches = {branch: branches[branch]}
    parts: dict[int, dict[str, Part]] = {i: {} for i in ids}
    targets: dict[int, Plans] = {i: {} for i in ids}
    for r in db.execute(
        select(t.part).where(
            guard,
            p.branch_code.in_(branches),
            p.run_id.in_(ids),
            p.section.in_(["detail", "plan"] if plan else ["detail"]),
        )
    ):
        if r.section == "detail":
            parts[r.run_id][r.kiot_code] = Part.model_validate(r.payload)
        else:
            for level, segment, name, v in r.payload:
                targets[r.run_id][r.branch_code, level, segment, name] = v
    v = t.v_sale.c
    daily = {
        (i, b): int(a)
        for i, b, a in db.execute(
            select(v.run_id, v.branch_code, func.sum(v.amount))
            .join(t.run, t.run.c.id == v.run_id)
            .where(
                v.run_id.in_(ids),
                v.doc_date == t.run.c.data_date,
                v.status == "COMPLETED",
                ~v.is_internal,
                v.branch_code.in_(branches),
                scope_filter(ctx, "sale", branch=v.branch_code, kiot=v.kiot_code),
            )
            .group_by(v.run_id, v.branch_code)
        )
    }
    rows = []
    for day, i in dates.values():
        selected = {
            k: b for k, b in branches.items() if any(x.branch == k for x in parts[i].values())
        }
        if not selected:
            continue
        period = Period(
            day,
            parts[i],
            selected,
            "Toàn công ty"
            if ctx.scope.branch_codes is None and ctx.scope.kiot_codes is None
            else "Phạm vi được giao",
            targets[i],
            False,
        )
        progress, _ = period.tables()
        keys = ([""] if len(selected) > 1 else []) + list(selected)
        for code, entry in zip(keys, progress, strict=True):
            subset = [x for x in parts[i].values() if not code or x.branch == code]
            stock = (
                Decimal(sum(s.amount for x in subset for s in x.stock))
                if all(x.capture for x in subset)
                else None
            )
            rows.append(
                Close(
                    day=day,
                    run=i,
                    branch=code,
                    progress=entry,
                    stock=stock,
                    pending=entry.forecast.actual - entry.completed.actual,
                    daily=Decimal(
                        sum(daily.get((i, b), 0) for b in selected if not code or b == code)
                    ),
                    full=day.day == monthrange(year, day.month)[1],
                    source=next(iter(subset)).plan_source if plan else "",
                )
            )
    return ExecutiveOverview(
        years=years,
        year=year,
        branches=branches,
        rows=rows,
        blocked=blocked(db),
        totals=[aggregate(rows, b) for b in dict.fromkeys(r.branch for r in rows)],
    )


def aggregate(rows: list[Close], branch: str) -> YearResult:
    """Word 3.10. No carry of pending orders or stock across closings."""
    subset = [r for r in rows if r.branch == branch]

    def combine(metric_name: str) -> YearMetric:
        metrics = [getattr(r.progress, metric_name) for r in subset]
        amount = sum((m.actual for m in metrics), Decimal(0))
        needed = (
            None
            if not metrics or any(m.target is None for m in metrics)
            else sum((m.target for m in metrics), Decimal(0))
        )
        return YearMetric(
            actual=amount,
            target=needed,
            variance=amount - needed if needed is not None else None,
            pace=amount / needed if needed else None,
        )

    return YearResult(branch=branch, completed=combine("completed"), purchase=combine("purchase"))
