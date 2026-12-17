"""M6. Read-only tools. Only gate-approved published versions enter the answer."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.money import safe_ratio
from app.platform.models import Branch, Kiot
from app.platform.permissions.policy import AuthContext, scope_filter

from ..business import plans, products
from ..checks.registry import BLOCK
from ..classification.repository import load_engine
from ..pipeline import tables as t
from ..reports import repository
from ..reports.ceo import KINDS, total
from ..reports.models import Metric, metric
from ..reports.snapshot import Part
from ..rules.models import GROUP_NAMES, WARNING_NAMES, RuleLine
from ..rules.normalize import seller_name, words
from .contracts import Evidence, Fact, Intent, Item, Stop, Tool, fact


@dataclass(frozen=True)
class Release:
    run: int
    day: date
    at: datetime
    captured: bool
    groups: bool
    internal: bool


def locations(db: Session) -> tuple[dict[str, str], dict[str, str]]:
    return (
        dict(db.execute(select(Branch.code, Branch.name)).tuples().all()),
        dict(db.execute(select(Kiot.code, Kiot.branch_code).where(Kiot.is_active)).tuples().all()),
    )


def releases(db: Session, ctx: AuthContext, i: Intent) -> dict[date, Release]:
    """ADR-019. Read only publication metadata here. Each V1 tool filters people too."""
    p = t.part.c
    passed = (
        select(t.checks.c.run_id)
        .where(t.checks.c.code.in_(BLOCK), t.checks.c.status == "PASS")
        .group_by(t.checks.c.run_id)
        .having(func.count() == len(BLOCK))
    )
    q = (
        select(
            t.run.c.data_date,
            t.run.c.id,
            t.run.c.published_at,
            *(
                func.bool_and(p.payload[k].as_boolean())
                for k in ("capture", "groups", "include_internal")
            ),
        )
        .join(t.part, p.run_id == t.run.c.id)
        .join(t.snapshot, t.snapshot.c.run_id == p.run_id)
        .where(t.run.c.status == "PUBLISHED", p.section == "detail", p.run_id.in_(passed))
    )
    for col, scope, chosen in (
        (p.branch_code, ctx.scope.branch_codes, i.branch),
        (p.kiot_code, ctx.scope.kiot_codes, i.kiot),
    ):
        if scope is not None:
            q = q.where(col.in_(scope))
        if chosen:
            q = q.where(col == chosen)
    return {
        day: Release(run, day, at, cap, groups, internal)
        for day, run, at, cap, groups, internal in db.execute(
            q.group_by(t.run.c.id).order_by(t.run.c.data_date.desc())
        )
    }


def link(page: str, **params: object) -> str:
    return (
        "/quan-tri/"
        + page
        + "?"
        + urlencode({k: v for k, v in params.items() if v not in ("", None)})
    )


def progress(key: str, title: str, m: Metric) -> list[Fact]:
    data = [
        fact("purchases" if key == "purchase" else key, title, m.actual),
        fact(key + "_plan", "Kế hoạch tháng", m.plan),
    ]
    valid = m.plan is not None and m.plan > 0
    data.extend(
        [
            fact(key + "_month", "Tỷ lệ tháng", m.month, "%"),
            fact(key + "_required", "Cần đạt", m.target if valid else None),
            fact(key + "_pace", "So với tiến độ", m.pace, "%"),
        ]
    )
    if valid and m.variance is not None:
        data.append(
            fact(
                key + "_gap",
                "Còn thiếu" if m.variance < 0 else "Vượt tiến độ" if m.variance else "Đúng tiến độ",
                abs(m.variance),
            )
        )
    return data


def overview(db: Session, ctx: AuthContext, i: Intent, r: Release, e: Evidence, demo: bool) -> None:
    report = repository.report(db, ctx, demo, r.day, i.branch or None, r.run)
    row = report.progress[0]
    show = ctx.allows("quan_tri", "see_plan") and ctx.scope.kiot_codes is None
    e.warnings.extend(w for w in report.warnings if e.tool == Tool.CEO or "kế hoạch" in w.lower())
    e.data.append(
        fact("pending", "Đơn chưa hoàn thành", row.forecast.actual - row.completed.actual)
    )
    metrics = [
        ("sales", "Doanh thu hoàn thành", row.completed),
        ("forecast", "Doanh thu dự kiến", row.forecast),
        ("purchase", "Thu mua thuần", row.purchase),
    ]
    if e.tool == Tool.PLAN:
        chosen = {i.branch: report.branches[i.branch]} if i.branch else report.branches
        grid = plans.grid(db, chosen, r.day.replace(day=1), False)
        segment = "BUY" if i.buying else "SALE"
        current = [
            x
            for x in grid.rows
            if x.level == "BRANCH"
            and x.segment.startswith(segment + "_")
            and (not i.kind or x.segment.endswith(i.kind))
        ]
        saved = total(int(x.amount) if x.amount is not None else None for x in current)
        e.data = [fact("saved", "Kế hoạch đã lưu", saved)]
        if i.people or i.allocation:
            people = [x for x in grid.rows if x.segment == ("BUY" if i.buying else "SALE")]
            e.data.extend(
                [
                    fact(
                        "recorded",
                        "Dòng đã có chỉ tiêu",
                        sum(x.amount is not None for x in people),
                        "dòng",
                    ),
                    fact(
                        "eligible",
                        "Cá nhân xác minh được",
                        sum(not x.restriction for x in people),
                        "người",
                    ),
                ]
            )
            e.warnings.append(
                "Chỉ tiêu lịch sử có thể thuộc nhóm hoặc nhãn chưa xác minh. "
                "Thu mua cá nhân chỉ so với hàng cũ."
            )
            for x in report.allocations:
                if x.segment == segment:
                    e.rows.append(
                        Item(
                            label=x.branch,
                            data=[
                                fact("assigned", "Đã phân bổ", x.assigned),
                                fact("target", "Kế hoạch đối chiếu", x.target),
                                fact("allocation_delta", "Chênh lệch", x.difference),
                            ],
                        )
                    )
            if i.people:
                for person in people[: i.limit]:
                    e.rows.append(
                        Item(
                            label=report.branches[person.branch]
                            + " · "
                            + seller_name(person.name)
                            + (" · lịch sử" if person.restriction else ""),
                            data=[fact("individual", "Chỉ tiêu đã lưu", person.amount)],
                        )
                    )
        if i.kind:
            # §8.3. Reuse the exact old/new row of the aggregate table.
            detail = report.tables[0].rows
            line = detail[(4 if i.buying else 1) + list(KINDS).index(i.kind)]
            limits = Part.model_validate(
                db.scalar(
                    select(t.part.c.payload)
                    .where(
                        t.part.c.run_id == r.run,
                        t.part.c.section == "detail",
                        t.part.c.branch_code.in_(chosen),
                    )
                    .limit(1)
                )
            ).options.color_thresholds
            value = line.values[2 if i.forecast and not i.buying else 4]
            if value is None:
                raise Stop("missing", "Chưa có số liệu chi tiết cho loại hàng này.")
            metrics = [
                (
                    "purchase" if i.buying else "forecast" if i.forecast else "sales",
                    KINDS[i.kind],
                    metric(
                        r.day,
                        int(value),
                        int(line.values[0]) if line.values[0] is not None else None,
                        limits,
                    ),
                )
            ]
        else:
            metrics = [metrics[2]] if i.buying else metrics[:2]
        if saved != metrics[0][2].plan:
            e.warnings.append(
                "Kế hoạch đã lưu khác bản phát hành. Tiến độ dưới đây theo bản đã phát hành."
            )
        e.source = "Kế hoạch tháng đã lưu và báo cáo CEO đã phát hành"
        e.href = link("ke-hoach", month=grid.month)
    for key, title, m in metrics:
        label = "Thu mua" if key == "purchase" else "Dự kiến" if key == "forecast" else "Hoàn thành"
        if show:
            fields = progress(key, title, m)
            for f in fields[1:]:
                f.label = label + " · " + f.label
            e.data.extend(fields)
            if not m.plan:
                e.warnings.append(
                    label
                    + (
                        " chưa có kế hoạch."
                        if m.plan is None
                        else " có kế hoạch bằng 0. Không tính được tỷ lệ."
                    )
                )
        else:
            e.data.append(fact("purchases" if key == "purchase" else key, title, m.actual))
    if e.tool == Tool.CEO:
        if r.captured:
            e.data.append(fact("inventory", "Giá trị tồn", report.tables[-3].rows[0].values[0]))
        for b in report.progress[1:]:
            fields = [
                fact("sales", "Doanh thu", b.completed.actual),
                fact("purchases", "Thu mua", b.purchase.actual),
            ]
            if show:
                fields.append(fact("sales_pace", "Tiến độ bán", b.completed.pace, "%"))
            e.rows.append(Item(label=b.label, data=fields))


def catalog(
    db: Session, request: Request, ctx: AuthContext, i: Intent, r: Release, e: Evidence
) -> None:
    quality = e.tool == Tool.QUALITY
    if i.listing_run and i.listing_run != r.run:
        raise Stop("clarify", "Danh sách đã thay đổi. Hãy tìm lại trước khi chọn dòng.")
    f = products.Filters(
        day=r.day,
        run=r.run,
        branch=i.branch,
        kiot=i.kiot,
        q=i.q if not i.sku else "",
        kind=i.kind,
        min_price=i.lo,
        max_price=i.hi,
        stocked=i.stocked,
        photo=None if quality else i.photo,
        negative=i.negative,
        inactive=True if i.inactive else None,
        quality=quality,
    )
    page = products.catalog(db, ctx, f, exact=i.sku, sort=i.sort, limit=3 if quality else i.limit)
    e.href = link(
        "chat-luong" if quality else "hang-hoa",
        **f.model_dump(exclude_defaults=True, mode="json") | {"q": i.sku or i.q, "quality": None},
    )
    if quality:
        e.data = [
            fact("warned", "Mã có cảnh báo", page.count, "mã"),
            fact("types", "Loại cảnh báo", len(page.counts), "loại"),
        ]
        for k, n in sorted(page.counts.items(), key=lambda x: -x[1]):
            e.rows.append(Item(label=WARNING_NAMES.get(k, k), data=[fact(k, "Số mã", n, "mã")]))
        if (
            ctx.scope.buyer_scope == "ALL"
            and ctx.scope.seller_scope == "ALL"
            and "PRODUCT_GROUP_PENDING" not in page.counts
        ):
            e.rows.append(
                Item(
                    label="Chờ phân loại",
                    data=[fact("PRODUCT_GROUP_PENDING", "Số mã", 0, "mã")],
                )
            )
        e.warnings.append(
            "Mỗi mã tại một Kiot chỉ tính một lần trong tổng, có thể "
            "thuộc nhiều cảnh báo. Mở danh sách để kiểm tra nguồn."
        )
        if i.focus and i.focus != "types":
            e.data.insert(
                0,
                fact(
                    i.focus,
                    WARNING_NAMES.get(i.focus, "Mã cần kiểm tra"),
                    page.counts.get(i.focus, 0),
                    "mã",
                ),
            )
            e.href = link(
                "chat-luong", day=r.day, run=r.run, branch=i.branch, kiot=i.kiot, warning=i.focus
            )
        if page.rows:
            e.warnings.append(
                "Ví dụ trong phạm vi được xem · "
                + ", ".join(x.kiot + " / " + x.code for x in page.rows)
            )
        return
    if i.sku and page.count > 1:
        codes = sorted({x.kiot for x in page.rows})
        e.warnings.append("Mã này có ở nhiều Kiot. Bạn muốn xem " + ", ".join(codes) + "?")
        e.data = [fact("ambiguous", "Số mã trùng", page.count, "mã")]
        return
    i.items = [(x.kiot, x.code) for x in page.rows]
    i.listing_run = page.run if i.items else None
    e.data = [fact("matches", "Số mã phù hợp", page.count, "mã")]
    if not page.count:
        return
    if page.captured and not i.sku:
        e.data.append(fact("units", "Tổng số lượng", page.units, "đơn vị"))
        if page.total is not None:
            e.data.append(fact("total", "Tổng giá trị tồn", page.total))
    if page.count > len(page.rows):
        e.warnings.append(f"Hiển thị {len(page.rows)} mã đầu tiên. Tổng tính trên toàn bộ kết quả.")
    if not page.captured:
        e.warnings.append("Thiếu bản chụp tồn. Chỉ tra cứu thông tin danh mục.")
    for x in page.rows:
        fields = [fact("price", "Giá bán", x.price)]
        if page.captured:
            fields.insert(0, fact("quantity", "Tồn", x.quantity, "đơn vị"))
        if ctx.allows("quan_tri", "see_cost"):
            fields.append(fact("cost", "Giá vốn", x.cost))
            if page.captured:
                fields.append(fact("inventory", "Giá trị tồn", x.value))
            if i.margin:
                fields.append(
                    fact(
                        "margin", "Biên dự kiến", Decimal(x.margin) / 100 if x.margin else None, "%"
                    )
                )
            if i.sku and not x.cost:
                e.warnings.append(
                    "Danh mục thiếu giá vốn. Giá trị tồn lấy độc lập từ số cuối "
                    "kỳ. Không suy ngược giá vốn từ tổng tồn."
                )
        fields.append(
            fact("age", "Tuổi tồn ước tính" if x.estimated else "Tuổi tồn", x.age, "ngày")
        )
        url = link("hang-hoa", day=r.day, run=r.run, kiot=x.kiot, q=x.code, open="1")
        e.rows.append(
            Item(label=f"{x.code} · {x.kiot} · {seller_name(x.name)}", data=fields, href=url)
        )
        if i.sku:
            e.href = url
            if i.history:
                info = products.detail(db, ctx, request, r.day, r.run, x.kiot, x.code)
                for move in info.history[:30]:
                    e.rows.append(
                        Item(
                            label=move.day.strftime("%d/%m/%Y"),
                            data=[fact("stock", "Tồn", move.quantity, "đơn vị")],
                        )
                    )


def suggest(db: Session, i: Intent, r: Release, e: Evidence) -> None:
    groups = load_engine(db, r.day).groups
    e.href = "/quan-tri/phan-loai"
    for name in i.names:
        result = groups.classify(RuleLine(kiot=i.kiot, code="", name=name), False)
        # §6.6. Recognize a named electric appliance only for advice, never change the catalog.
        group, rule = result.group, result.rule
        title = words(name)
        if group == "PENDING" and title in {"may giat", "may giat cua tren", "may giat cua truoc"}:
            group, rule = "G3", "§6.6 · Thiết bị dùng mô-tơ"
        if title.startswith(("phu kien", "linh kien")):
            parent = title.partition(" cua ")[2].partition(" da xac minh")[0]
            if not parent:
                group, rule = "PENDING", "R75"
            else:
                mother = groups.classify(RuleLine(kiot=i.kiot, code="", name=parent), False)
                group = "G3" if mother.group == "PENDING" and parent == "may giat" else mother.group
                rule = "R75 · Theo sản phẩm mẹ bạn cung cấp"
        e.rows.append(
            Item(
                label=seller_name(name),
                data=[
                    fact("group", "Gợi ý", GROUP_NAMES[group], ""),
                    fact("rule", "Căn cứ", rule, ""),
                ],
            )
        )
        if group == "PENDING":
            e.warnings.append(
                "Cần biết sản phẩm mẹ của phụ kiện hoặc công dụng chính trước khi xếp nhóm."
            )
    e.warnings.append("Đây là gợi ý. Chưa lưu quy tắc hoặc phê duyệt.")


def aggregate(
    db: Session, ctx: AuthContext, i: Intent, r: Release, e: Evidence, branches: dict[str, str]
) -> None:
    """§7-8. One published V1 per period. Totals are computed before ranking."""
    tool = e.tool
    stock = tool == Tool.STOCK
    buy = tool == Tool.BUY
    if stock and not r.captured:
        e.warnings.append("Thiếu bản chụp tồn vào ngày này. Không dùng số của ngày khác.")
        return
    if not stock and i.start and i.start.replace(day=1) != r.day.replace(day=1):
        raise Stop("clarify", "Hãy chọn một kỳ trong tháng để đối chiếu với báo cáo lũy kế.")
    c = (t.v_stock if stock else t.v_purchase if buy else t.v_sale).c
    guard = scope_filter(
        ctx,
        "inventory" if stock else "purchase" if buy else "sale",
        branch=c.branch_code,
        kiot=c.kiot_code,
        buyer=c.buyer_name,
        seller=c.get("seller_name"),
        requested_branches=[i.branch] if i.branch else None,
        requested_kiots=[i.kiot] if i.kiot else None,
    )
    filters = [guard, c.run_id == r.run]
    if i.kind:
        filters.append(c.cu_moi == i.kind)
    if stock:
        if i.negative and not i.inactive:
            filters.append(c.close_value < 0)
        if i.inactive:
            filters.append(c.import_year_label == "Không còn KD")
    else:
        filters.append(c.doc_date.between(i.start or r.day.replace(day=1), r.day))
        include = buy and r.internal and i.internal is None
        e.filters["transactions"] = "include" if include else "only" if i.internal else "exclude"
        if not include:
            filters.append(c.is_internal == bool(i.internal))
    fields = ["branch_code", "cu_moi", "buyer_name", "product_group", "import_year_label"]
    fields += (
        ["close_qty", "close_value", "import_date", "kiot_code", "product_code"]
        if stock
        else ["net_value", "expected_sale_value", "supplier_code"]
        if buy
        else ["amount", "status", "seller_name"]
    )
    query = select(*(c[k] for k in fields)).where(*filters)
    limits, labels = products.age_groups(db)
    if stock and (i.aged or i.axis == "age_bucket"):
        p = t.product.c
        created = (
            select(func.min(p.created_at_src))
            .where(p.run_id == r.run, p.kiot_code == c.kiot_code, p.code == c.product_code)
            .scalar_subquery()
        )
        query = query.add_columns(created.label("made"))
    rows = db.execute(query).all()
    axis = i.axis
    if stock and axis == "product_group" and not r.groups:
        axis = None
        e.warnings.append("Chưa phát hành bảng nhóm. Chỉ hiển thị tổng tồn hợp lệ.")
    grouped: dict[str, list[Any]] = defaultdict(list)
    selected = []
    for row in rows:
        days = None
        if stock and (i.aged or axis == "age_bucket"):
            imported = row.import_date or (
                row.made.astimezone(repository.ZONE).date() if row.made else None
            )
            days = (r.day - imported).days if imported else None
            if i.aged and (days is None or days <= 180):
                continue
        selected.append(row)
        if axis == "branch":
            key = branches[row.branch_code]
        elif axis == "cu_moi":
            key = KINDS[row.cu_moi]
        elif axis == "year_label":
            key = row.import_year_label
        elif axis == "age_bucket":
            key = (
                labels[next((n for n, limit in enumerate(limits) if days <= limit), len(limits))]
                if days is not None
                else "Không xác định"
            )
        elif axis == "product_group":
            key = GROUP_NAMES[row.product_group]
        elif axis == "buyer":
            key = seller_name(
                row.buyer_name or ("Hàng mới" if row.cu_moi == "NEW" else "Chưa xác định")
            )
        elif axis == "seller":
            key = seller_name(row.seller_name)
        elif axis == "supplier":
            key = row.supplier_code
        else:
            continue
        grouped[key or "Chưa xác định"].append(row)

    def amounts(items: list[Any]) -> list[Fact]:
        if stock:
            if i.quantity:
                return [fact("quantity", "Số lượng tồn", sum(x.close_qty for x in items), "đơn vị")]
            return [fact("inventory", "Giá trị tồn", sum(x.close_value for x in items))]
        if buy:
            paid = sum(x.net_value for x in items)
            data = [fact("purchases", "Nhập nội bộ" if i.internal else "Thu mua thuần", paid)]
            if ctx.allows("quan_tri", "see_margin", "see_cost"):
                resale = total(x.expected_sale_value for x in items)
                data.extend(
                    [
                        fact("resale", "Tiền bán dự kiến hàng mua", resale),
                        fact(
                            "margin",
                            "Tỷ suất lợi nhuận gộp dự kiến",
                            safe_ratio(resale - paid, resale) if resale is not None else None,
                            "%",
                        ),
                    ]
                )
            return data
        done = sum(x.amount for x in items if x.status == "COMPLETED")
        pending = sum(x.amount for x in items if x.status == "PENDING")
        return [
            fact("sales", "Điều chuyển đã hoàn thành" if i.internal else "Hoàn thành", done),
            fact(
                "pending",
                "Điều chuyển chưa hoàn thành" if i.internal else "Đơn chưa hoàn thành",
                pending,
            ),
            fact("forecast", "Điều chuyển dự kiến" if i.internal else "Dự kiến", done + pending),
        ]

    # Ranking, shares and the headline must use the same amount. Preserve
    # every other fact and the default order for ungrouped results.
    metric_key = i.focus or ("forecast" if i.forecast and tool == Tool.SALE else "")

    def measures(items: list[Any]) -> list[Fact]:
        values = amounts(items)
        if metric_key and grouped:
            values.sort(key=lambda x: x.key != metric_key)
        return values

    e.data = measures(selected)
    if tool == Tool.SALE:
        e.warnings.append(
            "Điều chuyển nội bộ, đã loại khỏi doanh thu."
            if i.internal
            else "Gồm phiếu trả âm, đã loại điều chuyển nội bộ."
        )
    if buy:
        if i.internal:
            e.warnings.append("Chỉ hiển thị nhập nội bộ.")
        elif r.internal and i.internal is None:
            e.warnings.append("Thu mua có tính nhập nội bộ theo cấu hình bản phát hành.")
        elif r.internal:
            e.title = "Thu mua không tính nhập nội bộ"
            e.warnings.append(
                "Đã loại nhập nội bộ theo yêu cầu. Số này khác phạm vi KPI đã phát hành."
            )
        else:
            e.warnings.append("Đã tách nhập nội bộ khỏi thu mua.")
    ranked = sorted(
        ((k, measures(v)) for k, v in grouped.items()),
        key=lambda x: (x[1][0].value is None, -int(x[1][0].value or 0), x[0]),
    )
    basis = e.data[0].value
    for key, values in ranked[: i.limit]:
        amount = values[0].value
        values.append(
            fact(
                "share",
                "Tỷ trọng",
                safe_ratio(int(amount), int(basis))
                if amount is not None and basis is not None
                else None,
                "%",
            )
        )
        e.rows.append(Item(label=key, data=values))
    if len(ranked) > i.limit:
        e.warnings.append(f"Hiện {i.limit} trên {len(ranked)} nhóm, tỷ trọng theo toàn bộ kết quả.")
    if not stock and i.axis == "product_group" and not r.groups:
        e.warnings.append("Phân loại chưa hoàn tất. Giữ các khoản chưa phân loại trong tổng.")
