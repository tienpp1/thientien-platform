"""§12. Compose only server facts. The model has no text channel to this response."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from fastapi import Request
from sqlalchemy.orm import Session

from app.platform.permissions.policy import AuthContext

from ..reports import repository
from ..reports.ceo import KINDS
from .contracts import Answer, Evidence, Intent, Item, Stop, Tool, fact
from .policy import available, check
from .tools import Release, aggregate, catalog, link, locations, overview, releases, suggest

TITLES = {
    Tool.CEO: "Báo cáo CEO",
    Tool.SALE: "Bán hàng",
    Tool.BUY: "Thu mua",
    Tool.STOCK: "Tồn kho",
    Tool.PLAN: "Kế hoạch và tiến độ",
    Tool.GROUP: "Gợi ý phân loại",
    Tool.SEARCH: "Hàng hóa",
    Tool.STATUS: "Ngày dữ liệu",
    Tool.QUALITY: "Chất lượng dữ liệu",
}
FOLLOW = {
    Tool.CEO: ["Tách bán hàng theo chi nhánh", "Tồn theo năm nhập", "Kế hoạch bán"],
    Tool.SALE: ["Tách theo chi nhánh", "Nếu tính cả đơn chờ?"],
    Tool.BUY: ["Theo nhà cung cấp", "Tách theo chi nhánh"],
    Tool.STOCK: ["Tách theo chi nhánh", "Chỉ xem hàng cũ", "Tồn theo năm nhập"],
    Tool.SEARCH: ["Chỉ xem hàng cũ", "Chỉ xem hàng còn tồn"],
    Tool.PLAN: ["Nếu tính cả đơn chờ?", "Mở báo cáo"],
    Tool.STATUS: ["Tóm tắt báo cáo gần nhất"],
    Tool.QUALITY: ["Bao nhiêu mã chưa có ảnh?"],
    Tool.GROUP: ["Gợi ý nhóm cho máy giặt"],
}


def status(e: Evidence, valid: dict[date, Release]) -> None:
    latest = next(iter(valid.values()))
    e.data = [
        fact("latest", "Ngày mới nhất", f"{latest.day:%d/%m/%Y}", ""),
        fact(
            "published",
            "Phát hành lúc",
            latest.at.astimezone(repository.ZONE).strftime("%H:%M %d/%m/%Y"),
            "",
        ),
        fact("days", "Số ngày đã phát hành", len(valid), "ngày"),
        fact("captures", "Có bản chụp tồn", sum(r.captured for r in valid.values()), "ngày"),
    ]
    for r in valid.values():
        if not r.captured:
            e.rows.append(
                Item(label=f"{r.day:%d/%m/%Y}", data=[fact("missing", "Tồn", "Thiếu bản chụp", "")])
            )


def summary_answer(db: Session, ctx: AuthContext, i: Intent, trace: UUID) -> Answer:
    from ..executive.overview import overview as yearly

    if not {Tool.PLAN, Tool.CEO} <= available(ctx):
        raise Stop("deny", "Bạn chưa được cấp quyền tổng quan và kế hoạch.")
    data = yearly(db, ctx, i.summary_year)
    branch = i.branch or (next(iter(data.branches)) if len(data.branches) == 1 else "")
    rows = [
        j
        for j in data.rows
        if j.branch == branch and (not i.summary_month or j.day.month == i.summary_month)
    ]
    if not rows:
        raise Stop("missing", "Chưa có lần chốt trong kỳ và phạm vi này.")
    closing = rows[-1]
    total = next(b for b in data.totals if b.branch == branch)
    period = f"{i.summary_month:02}/{data.year}" if i.summary_month else str(data.year)
    scope = data.branches.get(
        branch, "Toàn công ty" if ctx.scope.branch_codes is None else "Phạm vi được giao"
    )
    link_path = "/tong-quan" + ("/thang" if i.summary_month else "")
    ev = Evidence(
        tool=Tool.CEO,
        title="Tổng quan " + period,
        scope_applied=scope,
        period=period,
        data_date=closing.day,
        run_id=closing.run,
        href=f"{link_path}?year={data.year}&branch={branch}&month={closing.day.month}",
        source="Bản phát hành · " + ", ".join(f"{j.day:%d/%m} #{j.run}" for j in rows),
    )
    for name, title in [("completed", "Bán hoàn thành"), ("purchase", "Thu mua")]:
        item = getattr(closing.progress if i.summary_month else total, name)
        ev.data.extend(
            [
                fact(name, title, item.actual),
                fact(name + "_target", "Cần đạt · " + title, item.target),
                fact(name + "_variance", "Chênh so tiến độ · " + title, item.variance),
                fact(name + "_pace", "Đạt tiến độ · " + title, item.pace, "%"),
            ]
        )
    ev.data.extend(
        [
            fact("pending", "Đơn chờ tại ngày chốt", closing.pending),
            fact("stock", "Tồn vốn tại ngày chốt", closing.stock),
        ]
    )
    if not i.summary_month and len(rows) < 12:
        ev.warnings.append("Năm thiếu kỳ. Chỉ cộng các tháng có bản phát hành nêu ở nguồn.")
    if not closing.full:
        ev.warnings.append(f"Tháng chưa kết thúc. Chốt đến {closing.day:%d/%m/%Y}.")
    if any(x.value is None for x in ev.data):
        ev.warnings.append("Dấu gạch ngang là thiếu dữ liệu hoặc chưa tính được tỷ lệ.")
    ev.warnings.extend(data.blocked)
    return Answer(
        trace_id=trace,
        outcome="answer",
        evidence=[ev],
        message=f"{scope} · {period} · Bán hoàn thành {ev.data[0].formatted}, "
        f"thu mua {ev.data[4].formatted}. Chênh lệch tính trên các kỳ có dữ liệu.",
        suggestions=["Còn tháng 12?", "Tiến độ thu mua?"],
    )


def build(db: Session, request: Request, ctx: AuthContext, i: Intent, trace: UUID) -> Answer:
    names, kiots = locations(db)
    check(ctx, i, kiots)
    if i.summary_year:
        return summary_answer(db, ctx, i, trace)
    follow = FOLLOW[i.tools[0]]
    if Tool.CEO not in available(ctx):
        follow = [
            s
            for s in follow
            if s not in {"Mở báo cáo", "Tóm tắt báo cáo gần nhất", "Tách theo chi nhánh"}
        ]
    answer = Answer(trace_id=trace, outcome="answer", message="", suggestions=follow)
    for comparison in (False, True):
        if comparison and not (i.compare_day or i.compare_branch):
            break
        branch = (i.compare_branch if comparison else "") or i.branch
        day = (i.compare_day if comparison else None) or i.day
        assert day
        choice = i.model_copy(update={"branch": branch, "day": day}) if comparison else i
        if comparison and i.start == i.day:
            choice.start = day
        elif comparison and i.compare_day and i.start:
            choice.start = day.replace(day=1)
        valid = releases(db, ctx, choice)
        if not valid:
            raise Stop("missing", "Chưa có bản phát hành hợp lệ trong phạm vi này.")
        r = valid.get(day)
        if not r:
            latest = next(iter(valid.values()))
            answer.message = (
                f"Chưa có bản phát hành ngày {day:%d/%m/%Y}. Mốc gần nhất là {latest.day:%d/%m/%Y}."
            )
            if i.compare_day and i.day:
                answer.message = (
                    f"Chưa thể so sánh {i.day:%d/%m/%Y} với {i.compare_day:%d/%m/%Y}. "
                    + answer.message
                )
            answer.suggestions = ["Xem mốc gần nhất"]
            answer.outcome = "missing"
            if Tool.STATUS in available(ctx):
                answer.evidence.append(
                    Evidence(
                        tool=Tool.STATUS,
                        title="Mốc có dữ liệu",
                        scope_applied=names.get(branch, "Phạm vi được cấp"),
                        period=f"{latest.day:%d/%m/%Y}",
                        data_date=latest.day,
                        run_id=latest.run,
                        source="Lịch phát hành",
                    )
                )
            return answer
        allowed = ctx.scope.branch_codes
        scope = names.get(branch or kiots.get(i.kiot, "")) or (
            "Toàn công ty"
            if allowed is None and ctx.scope.kiot_codes is None
            else ", ".join(names[b] for b in allowed or [] if b in names) or "Phạm vi được cấp"
        )
        if i.kiot or ctx.scope.kiot_codes:
            scope += " · " + (i.kiot or ", ".join(ctx.scope.kiot_codes or []))
        if i.kind:
            scope += " · " + KINDS[i.kind]
        for tool in i.tools:
            personal = ctx.scope.buyer_scope != "ALL" or (
                tool == Tool.SALE and ctx.scope.seller_scope != "ALL"
            )
            label = scope
            if personal:
                label = (
                    "Theo phân công cá nhân"
                    if scope == "Toàn công ty"
                    else scope + " · theo phân công"
                )
            at = tool in (Tool.SEARCH, Tool.QUALITY, Tool.STOCK, Tool.STATUS, Tool.GROUP)
            start = choice.start if tool in (Tool.SALE, Tool.BUY) else None
            period = (
                f"{day:%d/%m/%Y}"
                if at or start == day
                else f"{start or day.replace(day=1):%d/%m/%Y} - {day:%d/%m/%Y}"
            )
            e = Evidence(
                tool=tool,
                title=TITLES[tool],
                period=period,
                scope_applied=label,
                data_date=day,
                source="Báo cáo CEO" if tool == Tool.CEO else "V1 đã phát hành",
                run_id=r.run,
                group_by=i.axis,
                filters={
                    k: str(v)
                    for k, v in choice.model_dump(mode="json").items()
                    if k
                    in {
                        "branch",
                        "kiot",
                        "kind",
                        "stocked",
                        "photo",
                        "lo",
                        "hi",
                        "sort",
                        "limit",
                        "negative",
                        "inactive",
                        "focus",
                        "quantity",
                        "aged",
                        "internal",
                    }
                    and v not in (None, "")
                },
            )
            e.filters["internal"] = str(bool(choice.internal))
            if repository.can_read(ctx):
                e.href = link(
                    "bao-cao-ceo", day=day, branch=branch or kiots.get(i.kiot, ""), run_id=r.run
                )
                if repository.blocked(db, day) or (tool == Tool.STATUS and repository.blocked(db)):
                    e.warnings.append("BLOCK · Bản mới bị chặn. Đang dùng bản đã phát hành hợp lệ.")
                    answer.outcome = "partial"
            if tool == Tool.STATUS:
                e.source = "Lịch phát hành và bản chụp tồn"
                status(e, valid)
            elif tool in (Tool.CEO, Tool.PLAN):
                overview(db, ctx, choice, r, e, request.app.state.config.app_mode == "demo")
                if (not r.captured and tool == Tool.CEO) or (
                    tool == Tool.PLAN
                    and any(f.key.endswith("_pace") and f.value is None for f in e.data)
                ):
                    answer.outcome = "partial"
            elif tool in (Tool.SEARCH, Tool.QUALITY):
                e.source = "Danh mục và xuất nhập tồn"
                catalog(db, request, ctx, choice, r, e)
                if tool == Tool.SEARCH:
                    if e.data and e.data[0].key == "ambiguous":
                        answer.outcome = "clarify"
                        answer.message = e.warnings.pop()
                        answer.suggestions = []
                    elif not e.rows:
                        answer.outcome = "missing"
                        answer.message = (
                            "Không tìm thấy mã phù hợp với bộ lọc trong phạm vi được xem."
                        )
                    elif i.sku:
                        answer.suggestions = ["Mở chi tiết", "Lịch sử tồn"]
                        answer.message = " · ".join(
                            f.label + " " + f.formatted
                            for f in e.rows[0].data
                            if f.key in {"quantity", "price"}
                        )
                        if i.explain and any("thiếu giá vốn" in w for w in e.warnings):
                            answer.message = next(w for w in e.warnings if "thiếu giá vốn" in w)
                        if (
                            i.cost
                            and not i.explain
                            and any(f.key == "cost" and f.value is None for f in e.rows[0].data)
                        ):
                            answer.outcome = "missing"
                            answer.message = "Chưa có giá vốn trong danh mục."
                    if not r.captured and answer.outcome == "answer":
                        answer.outcome = "partial"
            elif tool == Tool.GROUP:
                e.source = "Quy tắc phân nhóm §6.6"
                suggest(db, choice, r, e)
                if any("Cần biết" in w for w in e.warnings):
                    answer.outcome = "clarify"
                    answer.message = "Bạn có thể cho biết sản phẩm mẹ hoặc công dụng chính không?"
            else:
                aggregate(db, ctx, choice, r, e, names)
                if tool == Tool.STOCK:
                    if not r.captured:
                        answer.outcome = "missing"
                        answer.message = (
                            f"Thiếu bản chụp tồn ngày {day:%d/%m/%Y}. "
                            "Không thể kết luận tồn bằng 0."
                        )
                    elif not r.groups and i.axis == "product_group":
                        answer.outcome = "partial"
                        e.warnings.extend(
                            code + " · " + repository.WARN[code]
                            for code in ("W001", "C073")
                            if has_warning(db, r.run, code)
                        )
                if i.internal and tool in (Tool.BUY, Tool.SALE):
                    e.title = "Nhập nội bộ" if tool == Tool.BUY else "Điều chuyển nội bộ"
                if i.aged:
                    e.title += " trên 180 ngày"
                if i.inactive:
                    e.title += " · Không còn kinh doanh"
            answer.evidence.append(e)
    first = answer.evidence[0]
    if (i.compare_day or i.compare_branch) and len(answer.evidence) == 2:
        second = answer.evidence[1]
        if first.data and second.data and first.tool in (Tool.STOCK, Tool.SALE, Tool.BUY):
            target = i.measure(first.tool)
            a = next((f for f in first.data if f.key == target), None)
            b = next((f for f in second.data if f.key == target), None)
            if not a or not b or a.value is None or b.value is None:
                answer.outcome = "missing"
                answer.message = "Chưa đủ dữ liệu của cùng chỉ tiêu ở cả hai mốc để so sánh."
                return answer
            delta = Decimal(a.value) - Decimal(b.value)
            diff = fact("delta", "Mốc đầu trừ mốc sau", delta, a.unit)
            first.data.append(diff)
            answer.message = (
                f"{a.label} · {first.scope_applied} ({first.period}) "
                f"so với {second.scope_applied} ({second.period}) chênh {diff.formatted}."
            )
            if (
                first.tool != Tool.STOCK
                and i.compare_day
                and i.day
                and i.compare_day.day != i.day.day
                and i.start != i.day
            ):
                first.warnings.append("Hai kỳ có số ngày lũy kế khác nhau.")
    if not answer.message:
        target = i.measure(first.tool)
        primary = next((f for f in first.data if f.key == target), None)
        if first.tool == Tool.PLAN and i.allocation and first.rows:
            primary = next((f for f in first.rows[0].data if f.key == "allocation_delta"), primary)
        if (
            not primary
            and first.data
            and first.tool in (Tool.SEARCH, Tool.QUALITY, Tool.STATUS, Tool.GROUP)
        ):
            primary = first.data[0]
        if first.tool == Tool.PLAN and i.allocation and len(first.rows) > 1:
            answer.message = "Chênh lệch bằng số đã phân bổ trừ kế hoạch chi nhánh."
        elif i.people and first.tool == Tool.PLAN:
            info = {x.key: x.formatted for x in first.data}
            answer.message = (
                f"Đã ghi chỉ tiêu trên {info['recorded']}. Có {info['eligible']} được xác minh."
            )
        elif i.rank and first.rows and first.tool in (Tool.BUY, Tool.SALE, Tool.STOCK):
            leading = first.rows[0].data[0]
            if first.data[0].value is None:
                answer.outcome = "missing"
                answer.message = "Chưa đủ dữ liệu để xếp hạng theo chỉ tiêu này."
            else:
                answer.message = (
                    f"{first.rows[0].label} đứng đầu · {leading.label} · {leading.formatted}."
                )
        elif primary:
            answer.message = f"{primary.label} · {primary.formatted}."
        elif first.tool == Tool.PLAN:
            answer.message = "Chưa đủ kế hoạch hợp lệ để tính tiến độ."
        else:
            answer.message = first.title + " theo quy tắc hiện hành."
    if i.explain and first.tool not in (Tool.SEARCH, Tool.QUALITY):
        first.warnings.append(
            "Chỉ có thể xác minh các khoản trong bảng. Cần kiểm tra chứng "
            "từ trước khi kết luận nguyên nhân."
        )
    return answer


def has_warning(db: Session, run: int, code: str) -> bool:
    from sqlalchemy import select

    from ..pipeline import tables as t

    return bool(
        db.scalar(
            select(t.checks.c.status).where(
                t.checks.c.run_id == run,
                t.checks.c.code == code,
                t.checks.c.status.in_(["WARN", "FAIL"]),
            )
        )
    )
