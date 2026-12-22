"""§8.1, C015-C017. Chỉ ghi khi toàn bộ lần chạy qua cổng M3."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any, NamedTuple

if TYPE_CHECKING:
    from ..business.plans import Target

from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.platform.models import Kiot

from ..checks.registry import Gate
from ..pipeline import tables as t
from ..pipeline.build_v1 import Projection
from ..rules.reconciliation import Cells, differences, report_rows, totals
from ..sources.base import SourceBundle


class Colors(BaseModel):
    amber: Decimal = Field(ge=0, lt=1)
    green: Decimal = Field(gt=0)


class Options(BaseModel):
    version: int
    color_thresholds: Colors
    show_stock_sales_forecast: bool


class Purchase(NamedTuple):
    kind: str
    buyer: str
    supplier: str
    year: str
    internal: bool
    net: int
    expected: int | None


class Sale(NamedTuple):
    kind: str
    seller: str
    status: str
    destination: str
    amount: int


class Stock(NamedTuple):
    kind: str
    year: str
    buyer: str
    group: str
    amount: int
    aged: int


class Part(BaseModel):
    binding: int | None = None
    plan_source: str = "Kế hoạch tháng M5"
    branch: str
    source: str
    options: Options
    history: dict[date, int]
    capture: bool
    stale: bool = False
    returns_complete: bool = True
    groups: bool
    include_internal: bool
    purchases: list[Purchase] = Field(default_factory=list)
    sales: list[Sale] = Field(default_factory=list)
    stock: list[Stock] = Field(default_factory=list)


def reconcile(parts: dict[str, Part], projection: Projection, gate: Gate) -> None:
    """C015-17, E020. So sánh từng tổ hợp của chính bản chụp với từng dòng nguồn."""
    expected = report_rows(
        projection.source, internal_purchase_in_thu_mua=gate.payload["internal_purchase_in_thu_mua"]
    )
    buy: Cells = defaultdict(int)
    inventory: Cells = defaultdict(int)
    sale: Cells = defaultdict(int)
    for k, p in parts.items():
        for b in p.purchases:
            if not b.internal or p.include_internal:
                buy[
                    k,
                    p.branch,
                    b.kind,
                    b.buyer if b.kind == "OLD" else b.supplier,
                    b.year,
                    b.supplier,
                ] += b.net
        for s in p.sales:
            if not s.destination:
                sale[k, p.branch, s.kind, s.seller, s.status] += s.amount
        for v in p.stock:
            inventory[k, p.branch, v.kind, v.year, v.buyer if v.kind == "OLD" else "Hàng mới"] += (
                v.amount
            )
    wanted: Cells = defaultdict(int)
    for f in expected:
        if f.line.source == "STOCK":
            wanted[
                *f.key(("kiot", "branch", "kind", "year")), f.result.buyer_name or "Hàng mới"
            ] += f.value
    axes = ("kiot", "branch", "kind")
    buys = totals(
        (f for f in expected if f.line.source == "PURCHASE"),
        (*axes, "buyer_or_supplier", "year", "supplier"),
    )
    sold = totals(
        (f for f in expected if f.line.source in ("02a", "02b")), (*axes, "seller", "status")
    )
    for source, actual in ((buys, buy), (sold, sale), (wanted, inventory)):
        gate.errors["C016"] += len(differences(source, actual))
        gate.errors["C017"] += int(sum(source.values()) != sum(actual.values()))
    gate.finish()


def prepare(
    db: Session,
    run: int,
    day: date,
    bundles: list[SourceBundle],
    gate: Gate,
    projection: Projection,
) -> dict[str, Part]:
    opts = Options.model_validate(
        db.scalar(select(t.settings.c.value).where(t.settings.c.key == "reports"))
    )
    history = {
        r.data_date: r.id
        for r in db.execute(
            select(t.run.c.data_date, t.run.c.id).where(
                t.run.c.status == "PUBLISHED",
                t.run.c.data_date >= day.replace(day=1),
                t.run.c.data_date < day,
            )
        )
    }
    branches = {r.code: r.branch_code for r in db.scalars(select(Kiot))}
    parts = {
        b.kiot_code: Part(
            branch=branches[b.kiot_code],
            source=b.source_type,
            options=opts,
            history=history,
            capture=b.capture_stock,
            stale=b.stale,
            returns_complete=b.returns_complete,
            groups=gate.payload["group_stock_available"],
            include_internal=gate.payload["internal_purchase_in_thu_mua"],
        )
        for b in bundles
    }
    args = {"run": run, "day": day}
    for r in db.execute(
        text("""
        SELECT kiot_code,cu_moi,coalesce(buyer_name,''),
         trim(regexp_replace(supplier_name,'[[:space:]]+',' ','g')),import_year_label,is_internal,
         sum(net_value),
         CASE WHEN count(expected_sale_value)=count(*) THEN sum(expected_sale_value) END
        FROM v1_purchase WHERE run_id=:run GROUP BY 1,2,3,4,5,6 ORDER BY 1,2,3,4,5,6"""),
        args,
    ):
        parts[r[0]].purchases.append(
            Purchase(r[1], r[2], r[3], r[4], r[5], int(r[6]), None if r[7] is None else int(r[7]))
        )
    for r in db.execute(
        text("""
        SELECT kiot_code,cu_moi,seller_name,status,
         CASE WHEN is_internal THEN counterpart_branch ELSE '' END,sum(amount)
        FROM v1_sale WHERE run_id=:run GROUP BY 1,2,3,4,5 ORDER BY 1,2,3,4,5"""),
        args,
    ):
        parts[r[0]].sales.append(Sale(r[1], r[2], r[3], r[4], int(r[5])))
    for r in db.execute(
        text("""
        SELECT kiot_code,cu_moi,import_year_label,coalesce(buyer_name,'Hàng mới'),product_group,
         sum(close_value),coalesce(sum(close_value) FILTER (WHERE :day-coalesce(import_date,
          (SELECT (min(p.created_at_src) AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
           FROM src_product p WHERE p.run_id=v.run_id AND p.kiot_code=v.kiot_code
           AND p.code=v.product_code))>180),0)
        FROM v1_stock v WHERE run_id=:run GROUP BY 1,2,3,4,5 ORDER BY 1,2,3,4,5"""),
        args,
    ):
        parts[r[0]].stock.append(Stock(r[1], r[2], r[3], r[4], int(r[5]), int(r[6])))
    reconcile(parts, projection, gate)
    return parts


def freeze_plans(
    db: Session, day: date, ids: list[int], selected: list["Target"] | None = None
) -> None:
    """§10. Kế hoạch mẫu được tạo một lần vào ngày chốt kỳ."""
    targets: dict[str, list[list[Any]]] = defaultdict(list)
    if selected is not None:
        for item in selected:
            if item.amount is not None:
                targets[item.branch].append([item.level, item.segment, item.name, int(item.amount)])
    else:
        for row in db.execute(select(t.plans).where(t.plans.c.month == day.replace(day=1))):
            targets[row.branch_code].append([row.level, row.segment, row.key_name, row.amount])
    values = [
        dict(run_id=i, branch_code=b, kiot_code=k, section="plan", payload=targets[b])
        for i, b, k in db.execute(
            select(t.part.c.run_id, t.part.c.branch_code, t.part.c.kiot_code).where(
                t.part.c.section == "detail", t.part.c.run_id.in_(ids)
            )
        )
        if b in targets
    ]
    if values:
        db.execute(insert(t.part).on_conflict_do_nothing(), values)


def save(db: Session, run: int, day: date, parts: dict[str, Part]) -> None:
    from ..executive.targets import frozen

    selection = frozen(db, day.replace(day=1))
    if selection:
        for part in parts.values():
            part.binding = selection[0]
            part.plan_source = selection[1]
    db.execute(
        insert(t.part),
        [
            dict(
                run_id=run,
                branch_code=p.branch,
                kiot_code=k,
                section="detail",
                payload=p.model_dump(mode="json"),
            )
            for k, p in parts.items()
        ],
    )
    freeze_plans(db, day, [run], selection[2] if selection else None)
