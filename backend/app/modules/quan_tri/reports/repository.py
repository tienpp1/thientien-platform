"""§8.1, §13. Lọc Kiot từ SQL, chỉ đọc phần chi tiết của bản đã phát hành."""

from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import Row as SQLRow
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.platform.models import Branch
from app.platform.permissions.policy import AuthContext, scope_filter

from ..checks.registry import BLOCK
from ..pipeline import tables as t
from ..sources.demo import END
from .ceo import Period, Plans, allocations, plan_warnings
from .inventory import inventory
from .models import Issue, Report
from .snapshot import Part, Stock

ZONE = ZoneInfo("Asia/Ho_Chi_Minh")
WARN = {
    "W001": "Còn sản phẩm chờ phân loại. Chưa phát hành bảng tồn theo nhóm.",
    "C073": "Xung đột phân loại. Chưa phát hành bảng tồn theo nhóm.",
    "W002": "Thu mua chưa trừ hàng trả nhà cung cấp.",
    "W003": "Dữ liệu nguồn đã cũ hoặc đồng bộ lỗi.",
}


def can_read(ctx: AuthContext) -> bool:
    """ADR-005. Báo cáo tổng hợp đòi hỏi toàn bộ nhân viên trong phạm vi."""
    s = ctx.scope
    return (
        ctx.allows("quan_tri", "see_purchase", "see_cost")
        and s.buyer_scope == s.seller_scope == "ALL"
        and s.branch_codes != []
        and s.kiot_codes != []
    )


def publisher(ctx: AuthContext) -> bool:
    return (
        ctx.role == "admin"
        and ctx.allows("quan_tri", "publish_report")
        and ctx.scope.branch_codes is None
        and ctx.scope.kiot_codes is None
    )


def blocked(db: Session, day: date | None = None) -> list[str]:
    query = select(t.run).where(t.run.c.status.in_(["BLOCKED", "PUBLISHED"]))
    if day:
        query = query.where(t.run.c.data_date == day)
    last = db.execute(query.order_by(t.run.c.id.desc()).limit(1)).first()
    if not last or last.status != "BLOCKED":
        return []
    codes = list(
        db.scalars(
            select(t.checks.c.code)
            .where(t.checks.c.run_id == last.id, t.checks.c.status == "FAIL")
            .order_by(t.checks.c.code)
        )
    )
    return [f"{last.data_date:%d/%m/%Y} · " + ", ".join(codes)]


def releases(db: Session, ctx: AuthContext) -> list[SQLRow[tuple[int, date, datetime]]]:
    """§8.1. Thông báo và báo cáo dùng cùng phạm vi và điều kiện phát hành."""
    if not can_read(ctx):
        return []
    part = t.part.c
    guard = scope_filter(ctx, "purchase", branch=part.branch_code, kiot=part.kiot_code)
    eligible = select(part.run_id).where(guard, part.section == "detail").exists()
    passed = (
        select(func.count())
        .select_from(t.checks)
        .where(
            t.checks.c.run_id == t.run.c.id, t.checks.c.code.in_(BLOCK), t.checks.c.status == "PASS"
        )
        .scalar_subquery()
    )
    return list(
        db.execute(
            select(t.run.c.id, t.run.c.data_date, t.run.c.published_at)
            .join(t.snapshot, t.snapshot.c.run_id == t.run.c.id)
            .where(
                t.run.c.status == "PUBLISHED",
                eligible.where(part.run_id == t.run.c.id),
                passed == len(BLOCK),
            )
            .order_by(t.run.c.data_date.desc())
        )
    )


def report(
    db: Session,
    ctx: AuthContext,
    demo: bool,
    day: date | None = None,
    branch: str | None = None,
    run_id: int | None = None,
) -> Report:
    """§8, C022. Một ID cho tất cả khối, kể cả bản in và tệp tải."""
    if not can_read(ctx):
        raise ApiError(403, "FORBIDDEN", "Bạn không có quyền xem báo cáo.")
    part = t.part.c
    guard = scope_filter(ctx, "purchase", branch=part.branch_code, kiot=part.kiot_code)
    available = releases(db, ctx)
    current = next(
        (
            r
            for r in available
            if (day is None or day == r.data_date) and (run_id is None or run_id == r.id)
        ),
        None,
    )
    if current is None:
        raise ApiError(404, "NO_REPORT", "Chưa có bản phát hành hợp lệ trong phạm vi này.")
    day = current.data_date
    assert day is not None
    run = current.id
    branches = {
        b.code: b.name
        for b in db.scalars(
            select(Branch)
            .where(
                Branch.code.in_(
                    select(part.branch_code).where(
                        guard, part.run_id == run, part.section == "detail"
                    )
                )
            )
            .order_by(Branch.sort_order)
        )
    }
    if branch is not None and branch not in branches:
        raise ApiError(403, "FORBIDDEN", "Chi nhánh ngoài phạm vi được xem.")
    chosen = {branch: branches[branch]} if branch else branches
    scope = (
        next(iter(chosen.values()))
        if len(chosen) == 1
        else (
            "Tổng công ty"
            if ctx.scope.branch_codes is None and ctx.scope.kiot_codes is None
            else "Tổng phạm vi"
        )
    )
    allowed = guard & part.branch_code.in_(chosen)
    partial = ctx.scope.kiot_codes is not None
    sections = ["detail"]
    if ctx.allows("quan_tri", "see_plan") and not partial:
        sections.append("plan")
    plans: Plans = {}
    parts: dict[str, Part] = {}
    for row in db.execute(
        select(t.part).where(part.run_id == run, allowed, part.section.in_(sections))
    ):
        if row.section == "plan":
            for level, segment, name, value in row.payload:
                plans[row.branch_code, level, segment, name] = value
        else:
            parts[row.kiot_code] = Part.model_validate(row.payload)
    if not parts:
        raise ApiError(404, "NO_REPORT", "Chưa có bản phát hành.")
    if partial:
        scope += " · Kiot " + ", ".join(sorted(parts))
    period = Period(day, parts, chosen, scope, plans, ctx.allows("quan_tri", "see_margin"))
    progress, tables = period.tables()
    previous = {i: d for d, i in next(iter(parts.values())).history.items()}
    daily: dict[date, list[tuple[str, Stock]]] = {}
    unavailable = {day} if not all(p.groups for p in parts.values()) else set()
    if all(p.capture for p in parts.values()):
        daily[day] = [(p.branch, s) for p in parts.values() for s in p.stock]
    seen: dict[date, set[str]] = {}
    q = select(
        part.run_id,
        part.branch_code,
        part.kiot_code,
        part.payload["stock"],
        part.payload["groups"].as_boolean(),
    ).where(
        allowed,
        part.section == "detail",
        part.run_id.in_(previous),
        part.payload["capture"].as_boolean(),
    )
    for i, b, k, values, groups in db.execute(q):
        d = previous[i]
        if not groups:
            unavailable.add(d)
        seen.setdefault(d, set()).add(k)
        daily.setdefault(d, []).extend((b, Stock(*s)) for s in values)
    for d, codes in seen.items():
        if codes != parts.keys():
            daily.pop(d)
    tables.extend(inventory(period, daily, unavailable))
    issues: list[Issue] = []
    warnings = []
    group_reasons = []
    can_manage = ctx.allows("quan_tri", "manage_rules")
    can_plan = ctx.allows("quan_tri", "manage_plans")
    ask = "Liên hệ quản trị viên để kiểm tra."

    for row in db.execute(
        select(t.checks)
        .where(t.checks.c.run_id == run, t.checks.c.status.in_(["FAIL", "WARN"]))
        .order_by(t.checks.c.code)
    ):
        if row.code in WARN:
            prefix = row.code
            if row.code == "W001" and len(chosen) == len(branches) and scope == "Tổng công ty":
                prefix += f" · {row.detail['differences']} mã"
            warnings.append(prefix + " · " + WARN[row.code])
            grouping = row.code in ("C073", "W001")
            if grouping:
                reason = (
                    "Xung đột giữa tên và nhóm sản phẩm"
                    if row.code == "C073"
                    else (
                        f"{row.detail['differences']} sản phẩm đang chờ phân loại"
                        if scope == "Tổng công ty"
                        else "Bản phát hành còn sản phẩm chờ phân loại"
                    )
                )
                group_reasons.append(row.code + " · " + reason + ".")
                action = "Rà soát nhóm theo tên và quy tắc phân loại." if can_manage else ask
                impact = (
                    "Chỉ chặn bảng nhóm. Tổng tồn kho, tồn theo năm nhập và theo người thu mua "
                    "vẫn xem được ở các ngày có bản chụp hợp lệ."
                )
            else:
                reason = WARN[row.code].rstrip(".")
                action = "Kiểm tra nguồn trước khi chạy lại." if publisher(ctx) else ask
                impact = (
                    "Giá trị thu mua có thể thay đổi."
                    if row.code == "W002"
                    else "Kiểm tra thời gian đồng bộ trước khi sử dụng số liệu."
                )
            issues.append(Issue(code=row.code, summary=reason, impact=impact, action=action))
    if day in unavailable and group_reasons:
        tables[-1].note = " ".join(group_reasons) + (
            " Chỉ chặn bảng nhóm. Xem tổng tồn kho, tồn theo năm nhập và theo người thu mua "
            "ở các ngày có bản chụp hợp lệ."
        )

    if day not in daily:
        warnings.append("Không có bản chụp tồn ngày đã chọn.")
        issues.append(
            Issue(
                code="§8.3 IV",
                summary="Thiếu bản chụp tồn ngày đã chọn",
                impact="Cột ngày này để trống.",
                action="Chọn ngày khác có bản chụp.",
            )
        )
    if not plans and "plan" in sections:
        warnings.append("Chưa có kế hoạch tháng trong phạm vi này.")
        issues.append(
            Issue(
                code="§10",
                summary="Chưa có kế hoạch tháng trong phạm vi này",
                impact="Chưa tính được tỷ lệ và tiến độ.",
                action="Kiểm tra kế hoạch tháng." if can_plan else ask,
            )
        )
    assigned = allocations(plans, chosen)
    affected = {r.branch for r in assigned if r.difference}
    if affected:
        warnings.extend(plan_warnings(plans, chosen))
        issues.append(
            Issue(
                code="§10",
                summary=f"Kế hoạch nhân viên chưa khớp tại {len(affected)} chi nhánh",
                impact="KPI theo kế hoạch chi nhánh. Chênh lệch bằng tổng phân bổ nhân viên "
                "trừ kế hoạch chi nhánh. Bán gồm cũ và mới, thu mua cá nhân chỉ so hàng cũ.",
                action="Đối chiếu phân bổ với kế hoạch chi nhánh."
                if can_plan
                else "Trao đổi với người phụ trách kế hoạch.",
            )
        )
    days = monthrange(day.year, day.month)[1]
    # Word §3.7-8. Keep headings and parent totals in place.
    for tbl, pace in ((tables[1], -1), (tables[3], 8)):
        cursor = 0
        while cursor < len(tbl.rows):
            start = cursor
            while cursor < len(tbl.rows) and tbl.rows[cursor].level == 3:
                cursor += 1
            tbl.rows[start:cursor] = sorted(
                tbl.rows[start:cursor],
                key=lambda row: (row.values[pace] is None, row.values[pace] or 0),
            )
            cursor += 1
    return Report(
        plan_source=next(iter(parts.values())).plan_source if "plan" in sections else "",
        run_id=run,
        data_date=day,
        report_date=datetime.now(ZONE).date(),
        synced_at=current.published_at.astimezone(ZONE).strftime("%H:%M %d/%m/%Y"),
        scope=scope,
        branches=branches,
        dates=[r.data_date for r in available],
        sample_day=END if demo and any(r.data_date == END for r in available) else None,
        sources=[k + " · " + parts[k].source for k in sorted(parts)],
        demo=demo,
        days=days,
        elapsed=Decimal(day.day) / days,
        progress=progress,
        tables=tables,
        warnings=warnings,
        issues=issues,
        allocations=assigned,
        blocked=list(dict.fromkeys(blocked(db, day) + blocked(db))),
        can_publish=publisher(ctx),
        can_export=ctx.allows("quan_tri", "export_data"),
    )
