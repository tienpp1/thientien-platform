"""§9. Mỗi hàng ứng với một cặp Kiot và mã trong bản đã phát hành."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Request, Response
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import BigInteger, Boolean, Date, Integer, String, column, func, select, text, true
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

from app.core.errors import ApiError
from app.core.money import safe_ratio
from app.platform.audit.log import audit
from app.platform.auth.dependencies import DB, Current, require
from app.platform.models import Branch, Kiot
from app.platform.permissions.policy import AuthContext, scope_filter

from ..classification.models import ProductClassification as PC
from ..pipeline import tables as t
from ..rules.models import GROUP_NAMES, WARNING_NAMES, Kind, ProductGroup
from ..rules.normalize import fold
from .changes import invalid, latest, stale, xlsx

router = APIRouter(prefix="/api/products", tags=["products"])


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    day: date | None = None
    branch: str = ""
    kiot: str = ""
    kind: Kind | None = None
    buyer: list[str] = Field(default_factory=list)
    start: date | None = None
    end: date | None = None
    year: str = ""
    group: ProductGroup | None = None
    category: str = ""
    age: str = ""
    min_price: int | None = Field(default=None, ge=0, lt=10**18)
    max_price: int | None = Field(default=None, ge=0, lt=10**18)
    min_cost: int | None = Field(default=None, ge=0, lt=10**18)
    max_cost: int | None = Field(default=None, ge=0, lt=10**18)
    stocked: bool | None = None
    negative: bool = False
    photo: bool | None = None
    warning: str = ""
    inactive: bool | None = None
    q: str = Field(default="", max_length=180)
    page: int = Field(default=1, ge=1, le=1000000)
    size: Literal["15", "30", "60"] = "15"
    quality: bool = False
    run: int | None = None


Search = Annotated[Filters, Query()]


class ProductView(BaseModel):
    kiot: str
    branch: str
    code: str
    name: str
    kind: str
    buyer: str | None
    imported: date | None
    estimated: bool
    age: int | None
    year: str
    group: str
    category: str
    price: str | None
    cost: str | None = None
    margin: str | None = None
    quantity: str
    value: str | None = None
    incoming: str
    outgoing: str
    image: str | None
    warnings: list[str]
    rules: list[str]


class CatalogPage(BaseModel):
    day: date
    run: int
    rows: list[ProductView]
    count: int
    units: str
    total: str | None = None
    counts: dict[str, int]
    captured: bool


class CatalogOptions(BaseModel):
    branches: dict[str, str]
    kiots: dict[str, str]
    buyers: list[str]
    warnings: dict[str, str]
    groups: dict[str, str]
    ages: list[str]


class Movement(BaseModel):
    day: date
    document: str
    label: str
    quantity: str
    amount: str | None


class ItemDetail(BaseModel):
    item: ProductView
    history: list[Movement]
    movements: list[Movement]


def age_groups(db: Session) -> tuple[list[int], list[str]]:
    """§9.2. Cấu hình theo ngày, tách riêng trường hợp chỉ biết năm."""
    limits = db.scalar(select(t.settings.c.value).where(t.settings.c.key == "inventory_age_limits"))
    if limits is None:
        limits = [30, 90, 180, 365]
    if (
        not isinstance(limits, list)
        or not limits
        or not all(type(n) is int and n > 0 for n in limits)
        or sorted(set(limits)) != limits
    ):
        raise ApiError(409, "AGE_LIMITS", "Cần kiểm tra cấu hình nhóm tuổi tồn.")
    labels = [
        f"{start}-{end}"
        for start, end in zip([0] + [n + 1 for n in limits[:-1]], limits, strict=True)
    ]
    return limits, [*labels, f"Trên {limits[-1]}", "Theo năm", "Không xác định"]


COST_CODES = {"COST_MISSING", "DUPLICATE_CODE_PRICE"}


# Bổ sung mã ngừng kinh doanh chỉ tồn tại ở nguồn tồn. Không cộng giá vốn
# nhân số lượng để thay cho giá trị cuối kỳ. Khoản âm cũng lấy nguyên từ nguồn.
# Bản mới chưa có trong thống kê PostgreSQL thường bị ước lượng chỉ một dòng.
# Dùng tham số qua InitPlan để ước lượng theo kích thước trung bình mỗi bản,
# tránh lặp phép ghép danh mục 25.000 lần trước khi autovacuum cập nhật thống kê.
def _source(by_code: bool, by_kiot: bool) -> str:
    # Filter each source *before* DISTINCT, grouping and the materialized join.
    # Compare the same SKU key on both sides of the FULL JOIN. The value is bound,
    # never interpolated. Keep the outer scope check even when a Kiot is specified.
    product = "AND upper(btrim(code))=upper(btrim(:sku))" if by_code else ""
    line = "AND upper(btrim(product_code))=upper(btrim(:sku))" if by_code else ""
    if by_kiot:
        product += " AND kiot_code=:source_kiot"
        line += " AND kiot_code=:source_kiot"
    return f"""
WITH products AS (
 SELECT DISTINCT ON (kiot_code,upper(btrim(code))) kiot_code,upper(btrim(code)) sku,code,
 name,category_path,base_price,cost,images,created_at_src,is_active,on_hand
 FROM src_product WHERE run_id=(SELECT :run) {product}
 ORDER BY kiot_code,upper(btrim(code)),source_ref
), stock AS (
 SELECT kiot_code,upper(btrim(product_code)) sku,min(product_code) code,
 min(product_name) name,
 min(category_path) category_path,sum(close_qty) qty,sum(close_value) val,
 sum(in_qty) incoming,sum(out_qty) outgoing
 FROM src_stock_line WHERE run_id=(SELECT :run) {line} GROUP BY 1,2
), items AS (
 SELECT kiot_code,sku,coalesce(p.code,s.code) code,coalesce(p.name,s.name) AS name,
 coalesce(p.category_path,s.category_path) category,p.base_price price,p.cost,
 p.images->>0 AS image,(p.created_at_src AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS created,
 NOT coalesce(p.is_active,false) inactive,coalesce(s.qty,p.on_hand) quantity,
 coalesce(s.val,0) AS value,coalesce(s.incoming,0) incoming,coalesce(s.outgoing,0) outgoing
 FROM products p FULL JOIN stock s USING(kiot_code,sku)
), facts AS (
 SELECT DISTINCT ON (kiot_code,upper(btrim(product_code))) kiot_code,
 upper(btrim(product_code)) sku,cu_moi,buyer_name,
 import_date,import_year_label,product_group,rule_ids,warnings FROM v1_stock
 WHERE run_id=(SELECT :run) {line}
 ORDER BY kiot_code,upper(btrim(product_code)),source_ref
), alerts AS (
 SELECT kiot_code,upper(btrim(product_code)) sku,array_agg(distinct warning) extra FROM (
 SELECT kiot_code,product_code,unnest(warnings) warning FROM v1_purchase
 WHERE run_id=(SELECT :run) {line}
 AND :purchase_visible
 UNION ALL SELECT kiot_code,product_code,unnest(warnings) FROM v1_sale
 WHERE run_id=(SELECT :run) {line}
 AND :sale_visible
 ) events GROUP BY 1,2
), joined AS MATERIALIZED (
 -- Ghép theo cả Kiot và SKU trước khi lọc chi nhánh. Tránh so từng cặp mã
 -- trong cùng Kiot khi PostgreSQL ước lượng thấp số dòng của một chi nhánh.
 SELECT i.*,coalesce(v.cu_moi,c.cu_moi) kind,
 CASE WHEN v.sku IS NULL THEN c.buyer_name ELSE v.buyer_name END buyer,
 coalesce(v.import_date,c.import_date) imported,
 coalesce(v.import_year_label,c.import_year_label,'Không xác định') yr,
 coalesce(v.product_group,c.product_group,'PENDING') grp,
 coalesce(v.rule_ids,c.rule_ids,'{{}}') rules,
 coalesce(v.warnings,c.warnings,'{{}}') || coalesce(a.extra,'{{}}')
 || CASE WHEN i.image IS NULL THEN ARRAY['NO_IMAGE'] ELSE '{{}}' END
 || CASE WHEN coalesce(i.cost,0)=0 THEN ARRAY['COST_MISSING'] ELSE '{{}}' END AS flags
 FROM items i
 LEFT JOIN product_classification c ON c.kiot_code=i.kiot_code
 AND c.product_code=i.sku AND c.rule_version=(SELECT :version)
 LEFT JOIN facts v ON v.kiot_code=i.kiot_code AND v.sku=i.sku
 LEFT JOIN alerts a ON a.kiot_code=i.kiot_code AND a.sku=i.sku
)
SELECT j.*,k.branch_code AS branch,
 CAST(:day AS date)-coalesce(imported,CASE WHEN kind='NEW' THEN created END) age
FROM joined j JOIN kiot k ON k.code=j.kiot_code
"""


def dataset(
    db: Session, ctx: AuthContext, f: Filters, *, exact: str = ""
) -> tuple[int, date, Select[Any]]:
    run, day, version = latest(db, f.day)
    if f.run is not None and f.run != run:
        raise stale()
    cost = ctx.allows("quan_tri", "see_cost")
    if not cost and (f.min_cost is not None or f.max_cost is not None or f.warning in COST_CODES):
        raise ApiError(403, "COST", "Không có quyền lọc theo giá vốn.")
    by_kiot = bool(exact and f.kiot)
    statement = text(_source(bool(exact), by_kiot))
    if by_kiot:
        statement = statement.bindparams(source_kiot=f.kiot)
    if exact:
        statement = statement.bindparams(sku=exact)
    data = (
        statement.bindparams(
            run=run,
            version=version,
            day=day,
            purchase_visible=ctx.allows("quan_tri", "see_purchase")
            and ctx.scope.buyer_scope == "ALL",
            sale_visible=ctx.scope.seller_scope == "ALL" and ctx.scope.buyer_scope == "ALL",
        )
        .columns(
            *(
                column(k, String)
                for k in (
                    "kiot_code",
                    "branch",
                    "code",
                    "name",
                    "category",
                    "kind",
                    "buyer",
                    "yr",
                    "grp",
                    "image",
                )
            ),
            *(
                column(k, BigInteger)
                for k in ("quantity", "value", "incoming", "outgoing", "price", "cost")
            ),
            column("inactive", Boolean),
            column("imported", Date),
            column("age", Integer),
            column("rules", ARRAY(String)),
            column("flags", ARRAY(String)),
        )
        .subquery()
    )
    c = data.c
    guard = scope_filter(
        ctx,
        "inventory",
        branch=c.branch,
        kiot=c.kiot_code,
        buyer=c.buyer,
        requested_branches=[f.branch] if f.branch else None,
        requested_kiots=[f.kiot] if f.kiot else None,
    )
    flags: Any = c.flags
    if not cost:
        for code in COST_CODES:
            flags = func.array_remove(flags, code)
    q = select(data, flags.label("visible")).where(guard)
    if f.q.strip():
        q = q.where(
            func.lower(func.unaccent(func.concat_ws(" ", c.code, c.name))).contains(
                fold(f.q), autoescape=True
            )
        )
    if f.category:
        q = q.where(
            func.lower(func.unaccent(c.category)).contains(fold(f.category), autoescape=True)
        )
    for col, val in [(c.kind, f.kind), (c.yr, f.year), (c.grp, f.group)]:
        if val:
            q = q.where(col == val)
    if f.buyer:
        q = q.where(c.buyer.in_(f.buyer))
    for field, low, high in [
        (c.imported, f.start, f.end),
        (c.price, f.min_price, f.max_price),
        (c.cost, f.min_cost, f.max_cost),
    ]:
        if (isinstance(low, date) and isinstance(high, date) and low > high) or (
            isinstance(low, int) and isinstance(high, int) and low > high
        ):
            raise invalid("Khoảng lọc không hợp lệ. Kiểm tra lại giới hạn.")
        if low is not None:
            q = q.where(field >= low)
        if high is not None:
            q = q.where(field <= high)
    if f.age:
        by_year = c.yr.op("~")("^[0-9]{4}")
        limits, labels = age_groups(db)
        if f.age not in labels:
            raise invalid("Nhóm tuổi tồn không hợp lệ.")
        i = labels.index(f.age)
        if i < len(limits):
            q = q.where(c.age.between(0 if not i else limits[i - 1] + 1, limits[i]))
        elif i == len(limits):
            q = q.where(c.age > limits[-1])
        else:
            q = q.where(c.age.is_(None), by_year if i == len(limits) + 1 else ~by_year)
    for test, choice in [
        (c.quantity != 0, f.stocked),
        (c.image.is_not(None), f.photo),
        (c.inactive | (c.yr == "Không còn KD"), f.inactive),
    ]:
        if choice is not None:
            q = q.where(test if choice else ~test)
    if f.negative:
        q = q.where(c.quantity < 0)
    if f.warning:
        q = q.where(func.array_position(flags, f.warning).is_not(None))
    if f.quality:
        q = q.where(func.cardinality(flags) > 0)
    return run, day, q


def visible(ctx: AuthContext, row: Any) -> ProductView:
    item = ProductView(
        kiot=row.kiot_code,
        branch=row.branch,
        code=row.code,
        name=row.name,
        kind=row.kind or "UNKNOWN",
        buyer=row.buyer,
        imported=row.imported,
        estimated=row.imported is None and row.age is not None,
        age=row.age,
        year=row.yr,
        group=row.grp,
        category=row.category,
        price=str(row.price) if row.price is not None else None,
        quantity=str(row.quantity),
        incoming=str(row.incoming),
        outgoing=str(row.outgoing),
        image=row.image,
        rules=row.rules,
        warnings=sorted(set(row.visible)),
    )
    if ctx.allows("quan_tri", "see_cost"):
        item.cost = None if row.cost is None else str(row.cost)
        item.value = str(row.value)
        if ctx.allows("quan_tri", "see_margin") and row.cost and row.price:
            ratio = safe_ratio(row.price - row.cost, row.price)
            if ratio is not None:
                item.margin = str((ratio * 100).quantize(Decimal(".01"), rounding=ROUND_HALF_UP))
    return item


@router.get("/options")
def product_options(
    db: DB, ctx: Current, request: Request, day: date | None = None
) -> CatalogOptions:
    require(db, request, ctx, "quan_tri")
    _, _, version = latest(db, day)

    buyers = (
        select(PC.buyer_name)
        .join(Kiot, Kiot.code == PC.kiot_code)
        .where(
            PC.rule_version == version,
            scope_filter(
                ctx,
                "inventory",
                branch=Kiot.__table__.c.branch_code,
                kiot=Kiot.__table__.c.code,
                buyer=PC.__table__.c.buyer_name,
            ),
            PC.buyer_name.is_not(None),
        )
        .distinct()
        .order_by(PC.buyer_name)
    )
    allowed = (
        select(Kiot, Branch.name)
        .join(Branch, Branch.code == Kiot.branch_code)
        .where(Kiot.is_active)
    )
    if ctx.scope.branch_codes is not None:
        allowed = allowed.where(Kiot.branch_code.in_(ctx.scope.branch_codes))
    if ctx.scope.kiot_codes is not None:
        allowed = allowed.where(Kiot.code.in_(ctx.scope.kiot_codes))
    items = db.execute(allowed).all()
    return CatalogOptions(
        branches={k.branch_code: n for k, n in items},
        kiots={k.code: k.branch_code for k, _ in items},
        buyers=[n for n in db.scalars(buyers) if n],
        warnings={
            k: v
            for k, v in WARNING_NAMES.items()
            if ctx.allows("quan_tri", "see_cost") or k not in COST_CODES
        },
        groups=GROUP_NAMES,
        ages=age_groups(db)[1],
    )


@router.get("", response_model_exclude_unset=True)
def products(f: Search, db: DB, ctx: Current, request: Request) -> CatalogPage:
    require(db, request, ctx, "quan_tri")
    return catalog(db, ctx, f)


def catalog(
    db: Session,
    ctx: AuthContext,
    f: Filters,
    *,
    exact: str = "",
    sort: str = "code",
    limit: int | None = None,
) -> CatalogPage:
    """§9, §12. Share masking, scope and totals across UI and assistant."""
    run, day, q = dataset(db, ctx, f, exact=exact)
    if exact:
        q = q.where(func.upper(q.selected_columns.code) == exact.upper())
    data = q.cte("filtered")
    c = data.c
    # Một truy vấn cho tổng, số cảnh báo và trang hiện tại.
    summary = select(
        func.count().label("matches"),
        func.sum(c.quantity).label("units"),
        func.sum(c.value).label("total"),
    ).select_from(data)
    counts: dict[str, int] = {}
    if f.quality:
        alerts = (
            select(c.kiot_code, c.code, func.unnest(c.visible).label("flag")).distinct().subquery()
        )
        count = select(alerts.c.flag, func.count().label("n")).group_by(alerts.c.flag).subquery()
        summary = summary.add_columns(
            select(func.jsonb_object_agg(count.c.flag, count.c.n)).scalar_subquery().label("counts")
        )
    size = limit or int(f.size)
    order: list[Any] = [c.kiot_code, c.code]
    if sort in {"price", "age"}:
        order.insert(0, c[sort].desc().nulls_last())
    page = select(data).order_by(*order).offset((f.page - 1) * size).limit(size).subquery()

    totals = summary.subquery()
    result = db.execute(
        select(totals, page)
        .select_from(totals.outerjoin(page, true()))
        .order_by(
            *([page.c[sort].desc().nulls_last()] if sort in {"age", "price"} else []),
            page.c.kiot_code,
            page.c.code,
        )
    ).all()
    first = result[0]
    if f.quality:
        counts = first.counts or {}
    allowed_kiots = select(Kiot.code).join(Branch, Kiot.branch_code == Branch.code)
    if ctx.scope.branch_codes is not None:
        allowed_kiots = allowed_kiots.where(Kiot.branch_code.in_(ctx.scope.branch_codes))
    if ctx.scope.kiot_codes is not None:
        allowed_kiots = allowed_kiots.where(Kiot.code.in_(ctx.scope.kiot_codes))
    if f.branch:
        allowed_kiots = allowed_kiots.where(Kiot.branch_code == f.branch)
    if f.kiot:
        allowed_kiots = allowed_kiots.where(Kiot.code == f.kiot)
    captured = not any(
        not p
        for p in db.scalars(
            select(t.part.c.payload["capture"].as_boolean()).where(
                t.part.c.run_id == run,
                t.part.c.section == "detail",
                t.part.c.kiot_code.in_(allowed_kiots),
            )
        )
    )
    response = CatalogPage(
        day=day,
        run=run,
        rows=[visible(ctx, r) for r in result if r.code is not None],
        count=first.matches,
        units=str(first.units or 0),
        counts=counts,
        captured=captured,
    )
    if ctx.allows("quan_tri", "see_cost"):
        response.total = str(first.total or 0)
    return response


@router.get("/detail", response_model_exclude_unset=True)
def detail(
    db: DB, ctx: Current, request: Request, day: date, run: int, kiot: str, code: str
) -> ItemDetail:
    require(db, request, ctx, "quan_tri")
    _, _, q = dataset(db, ctx, Filters(day=day, kiot=kiot, run=run), exact=code)
    row = db.execute(q.where(q.selected_columns.code == code)).first()
    if not row:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy mã trong phạm vi được xem.")
    item = visible(ctx, row)
    cost = ctx.allows("quan_tri", "see_cost")
    moves = []
    for table, resource in ((t.v_purchase, "purchase"), (t.v_sale, "sale")):
        c = table.c
        guard = scope_filter(
            ctx,
            "purchase" if resource == "purchase" else "sale",
            branch=c.branch_code,
            kiot=c.kiot_code,
            buyer=c.buyer_name,
            seller=c.get("seller_name"),
        )
        for r in db.execute(
            select(table).where(
                guard,
                c.run_id == run,
                c.kiot_code == kiot,
                func.upper(c.product_code) == code.upper(),
            )
        ):
            if resource == "purchase":
                label = "Nhập nội bộ" if r.is_internal else "Thu mua"
                amount = str(r.net_value) if cost else None
            else:
                label = (
                    "Điều chuyển nội bộ"
                    if r.is_internal
                    else ("Bán hoàn thành" if r.status == "COMPLETED" else "Đơn chưa hoàn thành")
                )
                amount = str(r.amount)
            moves.append(
                Movement(
                    day=r.doc_date,
                    document=r.doc_code,
                    label=label,
                    quantity=str(r.qty),
                    amount=amount,
                )
            )
    s = t.v_stock.c
    guard = scope_filter(
        ctx, "inventory", branch=s.branch_code, kiot=s.kiot_code, buyer=s.buyer_name
    )
    history = []
    for r in db.execute(
        select(t.run.c.data_date, s.close_qty, s.close_value)
        .select_from(
            t.v_stock.join(t.run, t.run.c.id == s.run_id).join(
                t.daily,
                (t.daily.c.snap_date == t.run.c.data_date)
                & (t.daily.c.kiot_code == s.kiot_code)
                & (t.daily.c.product_code == s.product_code),
            )
        )
        .where(
            guard,
            s.kiot_code == kiot,
            func.upper(s.product_code) == code.upper(),
            t.run.c.status == "PUBLISHED",
            t.run.c.data_date <= day,
        )
        .order_by(t.run.c.data_date.desc())
    ):
        history.append(
            Movement(
                day=r.data_date,
                document="",
                label="Tồn cuối ngày",
                quantity=str(r.close_qty),
                amount=str(r.close_value) if cost else None,
            )
        )
    return ItemDetail(
        item=item, history=history, movements=sorted(moves, key=lambda m: m.day, reverse=True)
    )


@router.get("/export")
def export_catalog(f: Search, db: DB, ctx: Current, request: Request) -> Response:
    require(db, request, ctx, "quan_tri", "export_data")
    run, day, q = dataset(db, ctx, f)
    book = Workbook(write_only=True)
    demo = request.app.state.config.app_mode == "demo"
    ws = book.create_sheet("Hàng hóa · DỮ LIỆU GIẢ LẬP" if demo else "Hàng hóa")
    if demo:
        ws.oddHeader.center.text = "DỮ LIỆU GIẢ LẬP"
    ws.freeze_panes = "C2"
    cost = ctx.allows("quan_tri", "see_cost")
    margin = cost and ctx.allows("quan_tri", "see_margin")
    headers = [
        "Ngày dữ liệu",
        "Chi nhánh",
        "Kiot",
        "Mã",
        "Tên hàng",
        "Loại",
        "Người thu mua",
        "Ngày nhập",
        "Nhãn năm",
        "Tuổi tồn (ngày)",
        "Nhóm sản phẩm",
        "Nhóm KiotViet",
        "Giá bán (đồng)",
    ]
    if cost:
        headers.extend(["Giá vốn (đồng)", "Giá trị tồn (đồng)"])
    if margin:
        headers.append("Biên dự kiến (%)")
    ws.sheet_format.defaultColWidth = 26
    ws.column_dimensions["E"].width = 55
    ws.append([*headers, "Tồn", "Nhập", "Xuất", "Có ảnh", "Cảnh báo", "Bản phát hành"])
    for r in db.execute(
        q.order_by(q.selected_columns.kiot_code, q.selected_columns.code).execution_options(
            yield_per=500
        )
    ):
        p = visible(ctx, r)
        values: list[Any] = [
            day.strftime("%d/%m/%Y"),
            p.branch,
            p.kiot,
            p.code,
            p.name,
            {"OLD": "Cũ", "NEW": "Mới"}.get(p.kind, "—"),
            p.buyer,
            p.imported.strftime("%d/%m/%Y") if p.imported else None,
            p.year,
            f"{p.age} (ước tính)" if p.estimated else p.age,
            GROUP_NAMES[p.group],
            p.category,
            r.price,
        ]
        if cost:
            values.extend([r.cost, int(r.value)])
        if margin:
            values.append(Decimal(p.margin) if p.margin else None)
        values.extend(
            [
                int(p.quantity),
                int(p.incoming),
                int(p.outgoing),
                "Có" if p.image else "Không",
                ", ".join(WARNING_NAMES.get(k, k) for k in p.warnings),
                run,
            ]
        )
        cells = []
        for value in values:
            if isinstance(value, int) and abs(value) >= 10**15:
                value = str(value)
            cell = WriteOnlyCell(ws, value=value)
            if isinstance(value, str):
                cell.data_type = "s"
            cells.append(cell)
        ws.append(cells)
    buffer = BytesIO()
    book.save(buffer)
    audit(db, request, ctx.user_id, "product.export", target=run, object_type="report")
    return xlsx(buffer.getvalue(), f"hang-hoa-{day}")
