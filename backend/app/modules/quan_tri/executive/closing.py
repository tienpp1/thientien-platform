"""Bàn giao 0.21.119 §§3.4-3.10. Đọc đúng bản đã phát hành, xác nhận riêng."""

from collections import Counter
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from hashlib import sha256
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.platform.audit.log import audit
from app.platform.auth.dependencies import DB, Current
from app.platform.permissions.policy import AuthContext, scope_filter

from ..business.changes import Command, begin, invalid, record, stale
from ..business.plans import grid
from ..pipeline import tables as t
from ..reports.ceo import KINDS, columns
from ..reports.export_pdf import render
from ..reports.inventory import breakdown
from ..reports.models import Report, Table, metric
from ..reports.repository import ZONE, blocked, publisher, report
from ..reports.snapshot import Part, Stock
from ..rules.models import GROUP_NAMES
from .targets import review

router = APIRouter(prefix="/api/executive")
type Profile = Literal["CEO", "DN", "HN_LONG", "HN_NGHIA", "QN_TUYEN"]
type Trade = tuple[int, int]


def value(
    qty: int, cost: int, active: bool, prices: list[int], history: list[Trade]
) -> tuple[int | None, str]:
    """Một dòng V1. Làm tròn một lần sau khi nhân lượng, không làm tròn đơn giá."""
    positive = {x for x in prices if x > 0}
    if len(positive) > 1:
        return None, "Giá mâu thuẫn"
    if positive:
        return qty * positive.pop(), "Danh mục"
    if active:
        return None, "Chưa nhập giá"
    for (units, amount), source in zip(
        history, ("Bán hoàn thành", "Đơn chờ", "Mua thuần"), strict=False
    ):
        if units > 0 and amount > 0:
            return int(
                (Decimal(qty * amount) / units).quantize(Decimal(1), rounding=ROUND_HALF_UP)
            ), source
    if qty and cost * qty > 0:
        return cost, "Tạm theo vốn"
    return None, "Thiếu căn cứ"


class Trace(BaseModel):
    kiot: str
    code: str
    ref: str
    document: str
    rule: int
    qty: int
    amount: Decimal
    basis: str
    selling: Decimal | None


class Reconciliation(BaseModel):
    run: int
    binding: int | None
    verified: int | None
    source: str
    barriers: list[str]
    tables: list[Table]
    bases: dict[str, int]
    digest: str


def reconcile(db: Session, ctx: AuthContext, r: Report, branch: str | None) -> Reconciliation:
    run = r.run_id
    pc = t.part.c
    parts = {
        row.kiot_code: Part.model_validate(row.payload)
        for row in db.execute(
            select(t.part).where(
                pc.run_id == run,
                pc.section == "detail",
                scope_filter(ctx, "purchase", branch=pc.branch_code, kiot=pc.kiot_code),
                pc.branch_code.in_([branch] if branch else r.branches),
            )
        )
    }
    first = next(iter(parts.values()))
    limits = first.options.color_thresholds
    barriers = []
    if blocked(db, r.data_date):
        barriers.append("BLOCK · Bản mới bị chặn, cần kiểm tra lại nguồn.")
    groups = all(p.groups for p in parts.values())
    capture = all(p.capture for p in parts.values())
    if not groups:
        reasons = [
            f"{x.code} · {x.summary}. {x.action}" for x in r.issues if x.code in {"W001", "C073"}
        ]
        barriers.extend(
            reasons or ["Bảng nhóm chưa đủ điều kiện. Kiểm tra phân loại trước khi xác nhận."]
        )
    if not capture:
        barriers.append("Thiếu bản chụp tồn. Kiểm tra lại nguồn.")
    if first.binding is None:
        barriers.append("Kỳ M5 chưa gắn bản năm và KPI. Xác nhận tháng rồi phát hành lại.")
    elif publisher(ctx) and not branch and ctx.allows("quan_tri", "see_plan", "manage_plans"):
        month = r.data_date.replace(day=1)
        latest = review(db, month, grid(db, r.branches, month, False).revision)
        if not latest or latest.changed or latest.id != first.binding:
            barriers.append("Nguồn KPI hoặc kế hoạch đã đổi. Đối chiếu, xác nhận và phát hành lại.")
    sales = t.v_sale.c
    sale = Table(
        key="forecast",
        title="Doanh thu bán tồn dự kiến · V3/2025",
        heading="Năm nhập 1900-2025",
        columns=columns("Hoàn thành", "Đơn chờ", "Dự kiến"),
        rows=[],
    )
    routes: Counter[tuple[str, str, str, str]] = Counter()
    totals: dict[tuple[str, str], list[int]] = {}
    invalid_route = False
    for s in db.execute(
        select(
            sales.branch_code,
            sales.seller_name,
            sales.status,
            sales.amount,
            sales.import_year_label,
            sales.is_internal,
            sales.counterpart_branch,
        ).where(sales.run_id == run, sales.kiot_code.in_(parts))
    ):
        if s.is_internal:
            dest = s.counterpart_branch
            if (
                not dest
                or dest == s.branch_code
                or not s.seller_name.strip()
                or (dest not in r.branches and not branch and publisher(ctx))
            ):
                invalid_route = True
            routes[s.branch_code, s.seller_name, dest, s.status] += s.amount
        elif s.import_year_label.isdecimal() and 1900 <= int(s.import_year_label) <= 2025:
            for key in (
                ("", ""),
                (s.branch_code, ""),
                (s.branch_code, s.seller_name or "Chưa xác định"),
            ):
                totals.setdefault(key, [0, 0])[int(s.status == "PENDING")] += s.amount
    expected: Counter[tuple[str, str, str, str]] = Counter()
    for part in parts.values():
        for line in part.sales:
            if line.destination:
                expected[part.branch, line.seller, line.destination, line.status] += line.amount
    if invalid_route or routes != expected:
        barriers.append("Tuyến điều chuyển không khớp V1. Kiểm tra nơi gửi, Sales và nơi nhận.")
    totals.setdefault(("", ""), [0, 0])
    for (b, person), pair in sorted(totals.items()):
        sale.add(
            person or r.branches.get(b, r.scope),
            3 if person else int(bool(b)),
            limits,
            *pair,
            sum(pair),
        )
    tables = [sale]
    bases: Counter[str] = Counter()
    capital: list[tuple[str, Stock]] = []
    selling: list[tuple[str, Stock]] = []
    missing: list[tuple[str, Stock]] = []
    if capture:
        for trace, row in stocks(db, run, list(parts)):
            bases[trace.basis] += 1
            code = parts[trace.kiot].branch
            capital.append((code, row))
            if row.group not in GROUP_NAMES or row.group == "PENDING":
                if groups:
                    barriers.append("Mã chưa đủ nhóm. Kiểm tra danh sách chờ phân loại.")
                groups = False
            if trace.selling is None:
                missing.append((code, row._replace(amount=1)))
            else:
                selling.append((code, row._replace(amount=int(trace.selling))))
        if sum(item.amount for _, item in capital) != sum(
            s.amount for p in parts.values() for s in p.stock
        ):
            barriers.append("Lệch vốn tồn V1 và bản phát hành. Kiểm tra nguồn.")
        for axis, label in (
            ("year", "năm nhập"),
            ("buyer", "người thu mua"),
            ("group", "nhóm sản phẩm"),
        ):
            if axis == "group" and not groups:
                continue
            table = Table(
                key="dual-" + axis,
                title="Tồn theo " + label,
                heading="Phạm vi",
                columns=columns("Vốn", "Giá bán", "Mã thiếu giá"),
                rows=[],
            )
            cost_cells = breakdown(capital, axis)
            sale_cells = breakdown(selling, axis)
            absent = breakdown(missing, axis)
            for path, amt in sorted(cost_cells.items()):
                if path == ("aged",):
                    continue
                caption = r.scope
                if path:
                    caption = r.branches[path[0]]
                if len(path) == 2:
                    caption = KINDS[path[1]]
                if len(path) == 3:
                    caption = path[2]
                count = absent.get(path, 0)
                table.add(
                    caption,
                    len(path),
                    limits,
                    amt,
                    None
                    if count and ((not path and not selling) or path not in sale_cells)
                    else sale_cells.get(path, 0),
                    count,
                )
            table.note = "Giá bán chỉ cộng mã đủ giá. Xem căn cứ từng mã ở dòng nguồn."
            tables.append(table)
    verified = db.scalar(select(t.verified.c.change_id).where(t.verified.c.run_id == run))
    show_plan = ctx.allows("quan_tri", "see_plan") and ctx.scope.kiot_codes is None
    return Reconciliation(
        run=run,
        binding=first.binding if show_plan else None,
        source=first.plan_source if show_plan else "Ẩn theo quyền",
        verified=verified,
        barriers=barriers,
        tables=tables,
        bases=dict(bases),
        digest=sha256(
            str(
                (run, first.binding, sorted(routes.items()), [x.model_dump_json() for x in tables])
            ).encode()
        ).hexdigest(),
    )


def stocks(
    db: Session, run: int, kiots: list[str], *, code: str = "", offset: int | None = None
) -> list[tuple[Trace, Stock]]:
    v = t.v_stock.c
    p = t.product.c
    q = t.v_purchase.c
    s = t.v_sale.c
    # Aggregate each source before joining on the exact key to avoid multiplying V1 lines.
    cat = (
        select(
            p.kiot_code,
            p.code,
            func.bool_or(p.is_active).label("active"),
            func.array_agg(p.base_price).label("prices"),
        )
        .where(p.run_id == run, p.kiot_code.in_(kiots))
        .group_by(p.kiot_code, p.code)
        .subquery()
    )
    orders = (
        select(s.kiot_code, s.product_code, s.status, func.sum(s.qty), func.sum(s.amount))
        .where(s.run_id == run, s.kiot_code.in_(kiots), s.qty > 0, s.amount > 0, ~s.is_internal)
        .group_by(s.kiot_code, s.product_code, s.status)
    )
    buys = (
        select(q.kiot_code, q.product_code, func.sum(q.qty), func.sum(q.net_value))
        .where(q.run_id == run, q.kiot_code.in_(kiots), q.qty > 0, q.net_value > 0, ~q.is_internal)
        .group_by(q.kiot_code, q.product_code)
    )
    if code:
        orders = orders.where(s.product_code == code)
        buys = buys.where(q.product_code == code)
    history = {(k, c, a): (int(n), int(x)) for k, c, a, n, x in db.execute(orders)}
    history.update({(k, c, "BUY"): (int(n), int(x)) for k, c, n, x in db.execute(buys)})
    query = (
        select(t.v_stock, cat.c.active, cat.c.prices)
        .outerjoin(cat, (cat.c.kiot_code == v.kiot_code) & (cat.c.code == v.product_code))
        .where(v.run_id == run, v.kiot_code.in_(kiots))
        .order_by(v.kiot_code, v.product_code, v.source_ref)
    )
    if code:
        query = query.where(v.product_code == code)
    if offset is not None:
        query = query.offset(offset).limit(25)
    rows = []
    for item in db.execute(query):
        trades = [
            history.get((item.kiot_code, item.product_code, status), (0, 0))
            for status in ("COMPLETED", "PENDING", "BUY")
        ]
        price, note = value(
            item.close_qty,
            item.close_value,
            bool(item.active),
            [a for a in item.prices or [] if a],
            trades,
        )
        rows.append(
            (
                Trace(
                    kiot=item.kiot_code,
                    code=item.product_code,
                    ref=item.source_ref,
                    document="Tồn",
                    rule=item.rule_version,
                    qty=item.close_qty,
                    amount=Decimal(item.close_value),
                    basis=note,
                    selling=None if price is None else Decimal(price),
                ),
                Stock(
                    item.cu_moi,
                    item.import_year_label,
                    item.buyer_name or "Hàng mới",
                    item.product_group,
                    item.close_value,
                    0,
                ),
            )
        )
    return rows


@router.get("/closing")
def details(
    db: DB, ctx: Current, request: Request, run: int, branch: str | None = None
) -> Reconciliation:
    r = report(db, ctx, request.app.state.config.app_mode == "demo", branch=branch, run_id=run)
    return reconcile(db, ctx, r, branch)


@router.get("/traces")
def traces(
    db: DB,
    ctx: Current,
    run: int,
    section: Literal["purchase", "sale", "inventory"],
    branch: str | None = None,
    code: str = "",
    page: int = 1,
) -> list[Trace]:
    r = report(db, ctx, True, branch=branch, run_id=run)
    keys = [k.split(" · ")[0] for k in r.sources]
    offset = (max(1, min(page, 100000)) - 1) * 25
    if section == "inventory":
        return [a for a, _ in stocks(db, run, keys, code=code, offset=offset)]
    table = t.v_purchase if section == "purchase" else t.v_sale
    c = table.c
    stmt = select(table).where(c.run_id == run, c.kiot_code.in_(keys))
    if code:
        stmt = stmt.where(c.product_code == code)
    return [
        Trace(
            kiot=a.kiot_code,
            code=a.product_code,
            ref=a.source_ref,
            document=a.doc_code,
            rule=a.rule_version,
            qty=a.qty,
            amount=Decimal(a.net_value if section == "purchase" else a.amount),
            basis="Nội bộ"
            if a.is_internal
            else (
                "Thuần"
                if section == "purchase"
                else ("Đã bán" if a.status == "COMPLETED" else "Đơn chờ")
            ),
            selling=None,
        )
        for a in db.execute(stmt.order_by(c.kiot_code, c.source_ref).limit(25).offset(offset))
    ]


class ConfirmReport(Command):
    run: int
    digest: str


@router.post("/closing")
def verify(data: ConfirmReport, db: DB, ctx: Current, request: Request) -> int:
    if not publisher(ctx) or not ctx.allows("quan_tri", "manage_plans", "see_plan", "see_margin"):
        raise ApiError(403, "PUBLISH", "Không được xác nhận V3.")
    if receipt := begin(db, ctx, data):
        return receipt.change
    r = report(db, ctx, True, run_id=data.run)
    item = reconcile(db, ctx, r, None)
    if item.verified:
        return item.verified
    if item.barriers or not item.binding:
        raise invalid(" ".join(item.barriers))
    if item.digest != data.digest or report(db, ctx, True, day=r.data_date).run_id != item.run:
        raise stale()
    change = record(
        db,
        request,
        ctx,
        data,
        "report.verify",
        {"binding": item.binding, "digest": item.digest},
        item.run,
    ).change
    db.execute(
        insert(t.verified).values(
            run_id=item.run, binding_id=item.binding, change_id=change, digest=item.digest
        )
    )
    return change


def narrow(tbl: Table, indices: list[int]) -> None:
    tbl.columns = [tbl.columns[i] for i in indices]
    for row in tbl.rows:
        row.values = [row.values[i] for i in indices]
        row.tones = [row.tones[i] for i in indices]


@router.get("/profile")
def profile_pdf(db: DB, ctx: Current, request: Request, run: int, profile: Profile) -> Response:
    """§3.10. Nominal export layouts never grant permissions."""
    branch = None if profile == "CEO" else profile.split("_")[0]
    full = profile in ("CEO", "HN_LONG")
    if (
        not ctx.allows("quan_tri", "export_data")
        or ctx.scope.kiot_codes is not None
        or (not branch and ctx.scope.branch_codes is not None)
        or ((full or profile == "DN") and not ctx.allows("quan_tri", "see_margin"))
    ):
        raise ApiError(403, "PROFILE", "Hồ sơ vượt quyền hiện có.")
    r = report(db, ctx, request.app.state.config.app_mode == "demo", branch=branch, run_id=run)
    info = reconcile(db, ctx, r, branch)
    r.warnings.append("Kế hoạch · " + info.source)
    r.warnings.append(
        ("Xác nhận V3 #" + str(info.verified) if info.verified else "Chưa xác nhận đủ V3")
        + " · Xuất "
        + datetime.now(ZONE).strftime("%H:%M %d/%m/%Y")
    )
    detail, buy, _, sales, transfers = r.tables[:5]
    if profile == "DN":
        # M8 row order is sales and purchases, each total / NEW / OLD.
        row = next(a for a in buy.rows if a.level == 2 and a.label == KINDS["NEW"])
        if row.values[2] is None:
            raise stale()
        pc = t.part.c
        raw = db.scalar(
            select(pc.payload)
            .where(pc.run_id == run, pc.section == "detail", pc.branch_code == "DN")
            .limit(1)
        )
        limits = Part.model_validate(raw).options.color_thresholds
        r.progress[0].purchase = metric(
            r.data_date,
            int(row.values[2]),
            int(row.values[0]) if row.values[0] is not None else None,
            limits,
        )
        r.scope += " · Chỉ mua mới"
        r.progress[0].label = r.scope
        r.allocations = [a for a in r.allocations if a.segment == "SALE"]
        r.warnings = [
            v for v in r.warnings if "thu mua" not in v.lower() and "phân bổ" not in v.lower()
        ]
        detail.rows = [*detail.rows[:3], detail.rows[4]]
        detail.rows[-1].label = "B. Thu mua mới"
        buy.rows = buy.rows[
            buy.rows.index(row) : next(
                i for i, a in enumerate(buy.rows) if a.level == 2 and a.label == KINDS["OLD"]
            )
        ]
        buy.title = "II. Chỉ thu mua hàng mới"
    if not full and profile != "DN":
        narrow(buy, [0, 1, 2, len(buy.columns) - 2, len(buy.columns) - 1])
        buy.note = ""
    if full or profile == "DN":
        buy.columns.append(columns("LNG tiền")[0])
        for entry in buy.rows:
            cost, expected = entry.values[2:4]
            entry.values.append(
                expected - cost if cost is not None and expected is not None else None
            )
            entry.tones.append("neutral")
    # The historical inventory tables are capital only. Build an allow-list for each layout.
    for table in info.tables[1:]:
        if not full:
            narrow(table, [1, 2])
    r.tables = [detail, buy, sales, transfers, *info.tables]
    if len(info.tables) < 4:
        r.warnings.extend(
            v
            for v in info.barriers
            if v.startswith(("W001", "C073", "Thiếu bản", "Bảng nhóm"))
            and not any(w.startswith(v.split()[0]) for w in r.warnings)
        )
    audit(db, request, ctx.user_id, "report.export." + profile, target=run, object_type="report")
    return Response(
        render(r),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="BC-{profile}-{r.data_date}-{run}.pdf"'
        },
    )
