"""Review PR10. Define each turn before looking at the assistant response.

The unmodified YAML supplies the account, scenario, final outcome and tool names.
All scopes, dates, indicators and exceptions below describe the synthetic fixture.
"""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.quan_tri.ai.contracts import Answer, Evidence

from .headline import LABELS, audit_primary

END = date(2026, 12, 10)
BRANCH = {"DN": "Đà Nẵng", "HN": "Hà Nội", "QN": "Quy Nhơn", "HCM": "Hồ Chí Minh"}
SCOPES = {
    3: ["DN"],
    5: ["", "HN"],
    9: ["HCM"],
    19: ["DN", ""],
    25: ["DN"],
    29: ["HN", "QN"],
    33: ["", "DN", "DN"],
    34: ["DN", "DN", "DN"],
    38: ["HN"],
    42: ["QN"],
    50: ["DN"],
    52: ["HN", "HN"],
    55: ["HCM"],
    56: ["", "", "HN"],
    64: ["DN"],
    65: ["DN"],
    67: ["DN"],
    68: ["DN"],
    69: ["DN"],
    118: ["HN"],
    119: ["DN"],
    121: ["HN", "DN"],
    123: ["DN"],
}
AXIS = {
    13: "branch",
    14: "cu_moi",
    15: "seller",
    16: "product_group",
    17: "buyer",
    23: "supplier",
    24: "buyer",
    26: "branch",
    27: "branch",
    32: "branch",
    37: "year_label",
    38: "buyer",
    39: "product_group",
    45: "branch",
    83: "product_group",
}
INDICATOR = {
    "get_ceo_summary": "sales",
    "get_sales": "sales",
    "get_purchases": "purchases",
    "get_inventory": "inventory",
    "get_plan_progress": "sales_plan",
    "get_data_quality": "warned",
    "get_data_status": "latest",
    "search_products": "matches",
    "suggest_product_group": "group",
}
METRICS = {
    6: "pending",
    7: "forecast",
    8: "forecast",
    22: "resale",
    44: "quantity",
    46: "quantity",
    47: "price",
    48: "cost",
    49: "inventory",
    53: "ambiguous",
    59: "purchase_plan",
    60: "sales_pace",
    61: "sales_gap",
    62: "forecast_gap",
    63: "purchase_gap",
    64: "allocation_delta",
    65: "eligible",
    66: "sales_pace",
    67: "sales_pace",
    68: "sales_pace",
    69: "sales_pace",
    71: "NO_IMAGE",
    72: "COST_MISSING",
    73: "PRODUCT_GROUP_PENDING",
    76: "types",
    81: "PRODUCT_GROUP_PENDING",
    82: "PRODUCT_GROUP_PENDING",
    96: "price",
    116: "calendar",
    124: "price",
}


@dataclass(frozen=True)
class Target:
    tool: str
    metric: str
    day: date = END
    start: int = 1
    branch: str = ""
    kiot: str = ""
    kind: str = ""
    axis: str | None = None
    internal: bool = False
    aged: bool = False
    inactive: bool = False
    negative: bool = False
    stocked: bool = False
    query: str = ""

    @property
    def period(self) -> str:
        start = self.day.replace(day=self.start)
        if (
            self.tool
            in {
                "get_inventory",
                "get_data_status",
                "get_data_quality",
                "search_products",
                "suggest_product_group",
            }
            or start == self.day
        ):
            return f"{self.day:%d/%m/%Y}"
        return f"{start:%d/%m/%Y} - {self.day:%d/%m/%Y}"


def targets(case: dict[str, Any], turn: int) -> tuple[str, list[Target]]:
    n = int(case["id"].split("-")[1])
    last = turn == len(case["turns"])
    result = case["expected"]["outcome"] if last else "clarify" if n == 115 else "answer"
    if result in {"deny", "limited"} or not case["expected"]["tools"]:
        return result, []
    day = {
        10: END.replace(day=3),
        18: END.replace(day=9),
        20: END.replace(day=7),
        40: date(2026, 11, 13),
        41: END.replace(day=3),
    }.get(n, END)
    if 67 <= n <= 69:
        day = END.replace(month=10)
    branch = SCOPES[n][turn - 1] if n in SCOPES else ""
    kiot = ""
    query = ""
    if n in {46, 47, 48, 49, 54, 74, 96, 108, 109, 124}:
        kiot = "HN" if n == 124 and last else "DN_CU"
        branch = "HN" if kiot == "HN" else "DN"
        if n != 74:
            query = {
                54: "KHONGCOTRONGDEMO999",
                108: "GHICHU01",
                109: "GHICHU02",
                124: "SPTRUNG",
            }.get(n, "C020826TT1585")
    if n == 52 and last:
        kiot = "HN"
    if n == 56:
        query = "may lanh"
    if n == 52 and not last:
        query = "tu lanh"
    if n == 50:
        query = "may lanh den"
    kind = ""
    if n in {25, 64} or (n == 33 and last) or (n == 56 and turn > 1):
        kind = "OLD"
    if n == 27 or (n == 34 and turn == 1):
        kind = "NEW"
    parts = []
    for tool in case["expected"]["tools"]:
        metric = METRICS.get(n, INDICATOR[tool]) if last else INDICATOR[tool]
        parts.append(
            Target(
                tool,
                metric,
                day,
                day.day if n in (12, 18) else 1,
                branch,
                kiot,
                kind,
                AXIS.get(n) if last else None,
                internal=n == 28,
                aged=n == 35,
                inactive=n == 36,
                negative=n == 36,
                stocked=n in (50, 55, 94),
                query=query,
            )
        )
    if n == 18 and last:
        parts.append(Target("get_sales", "sales", END, 10))
    if n == 34 and last:
        parts.append(Target("get_inventory", "inventory", branch="HN"))
    if n == 43:
        parts = [Target("get_inventory", "inventory", END.replace(day=d)) for d in (9, 10)]
    return result, parts


def check_request(e: Evidence, target: Target, account: str, run: int) -> None:
    assert e.tool.value == target.tool, (e.tool, target.tool)
    assert e.period == target.period, (e.period, target.period)
    assert (e.data_date, e.run_id) == (target.day, run)
    assert e.group_by == target.axis, (e.group_by, target.axis)
    if target.metric == "calendar":
        assert e.source == "Lịch phát hành" and not e.data and not e.rows
        return
    source = {
        "get_ceo_summary": "Báo cáo CEO",
        "get_plan_progress": "Kế hoạch tháng đã lưu và báo cáo CEO đã phát hành",
        "get_data_status": "Lịch phát hành và bản chụp tồn",
        "search_products": "Danh mục và xuất nhập tồn",
        "get_data_quality": "Danh mục và xuất nhập tồn",
        "suggest_product_group": "Quy tắc phân nhóm §6.6",
    }.get(target.tool, "V1 đã phát hành")
    assert e.source == source, (e.source, source)
    if target.tool in {"get_sales", "get_purchases"}:
        assert e.filters["transactions"] == ("only" if target.internal else "exclude")
    scope = BRANCH.get(target.branch, "Toàn công ty")
    if account in {"sales.demo", "qlcn.danang.demo", "thumua.hoang.demo"}:
        scope = "Đà Nẵng"
    if target.kiot:
        scope += " · " + target.kiot
    if target.kind:
        scope += " · " + {"OLD": "Hàng cũ", "NEW": "Hàng mới"}[target.kind]
    if account == "thumua.hoang.demo" or (account == "sales.demo" and target.tool == "get_sales"):
        scope += " · theo phân công"
    assert e.scope_applied == scope, (e.scope_applied, scope)
    for k in ("branch", "kiot", "kind", "internal", "aged", "inactive", "negative"):
        expected = str(getattr(target, k))
        assert e.filters.get(k, "") == expected, (k, e.filters.get(k), expected)
    if target.tool == "search_products":
        assert e.filters.get("stocked") == ("True" if target.stocked else None)
        if target.query:
            assert e.href and parse_qs(urlsplit(e.href).query).get("q") == [target.query]
    if target.tool == "get_inventory" and target.day in {date(2026, 11, 13), date(2026, 12, 3)}:
        assert not e.data and not e.rows
    else:
        keys = {x.key for x in e.data} | {x.key for row in e.rows for x in row.data}
        assert target.metric in keys, (target.metric, keys)


def source_amounts(db: Session, t: Target, account: str, run: int) -> dict[str, str]:
    # SQL parameters are derived only from the question contract and the release ledger.
    args: dict[str, Any] = dict(
        run=run,
        end=t.day,
        start=t.day.replace(day=t.start),
        branch="DN" if account in {"qlcn.danang.demo", "sales.demo"} else t.branch,
        kiot=t.kiot,
        kind=t.kind,
        internal=t.internal,
        account=account,
    )
    where = """run_id=:run and (:branch='' or branch_code=:branch)
             and (:kiot='' or kiot_code=:kiot) and (:kind='' or cu_moi=:kind)"""
    dates = " and doc_date between :start and :end and is_internal=:internal"
    values: dict[str, str] = {}
    if t.tool in {"get_sales", "get_ceo_summary", "get_plan_progress"} and not (
        t.tool == "get_plan_progress"
        and t.metric.startswith(("purchase", "allocation", "eligible"))
    ):
        seller = ""
        if account == "sales.demo":
            seller = """and (kiot_code,seller_name) in (select kiot_code,display_name
                       from seller_alias join app_user on app_user.id=user_id
                       where username=:account)"""
        done, pending = db.execute(
            text(
                """select
          coalesce(sum(amount) filter(where status='COMPLETED'),0),
          coalesce(sum(amount) filter(where status='PENDING'),0)
          from v1_sale where """
                + where
                + dates
                + " "
                + seller
            ),
            args,
        ).one()
        values.update(sales=str(done), forecast=str(done + pending))
        if t.tool != "get_plan_progress":
            values["pending"] = str(pending)
    if t.tool in {"get_ceo_summary", "get_purchases"} or (
        t.tool == "get_plan_progress"
        and t.metric.startswith(("purchase", "allocation", "eligible"))
    ):
        values["purchases"] = str(
            db.scalar(
                text("select coalesce(sum(net_value),0) from v1_purchase where " + where + dates),
                args,
            )
        )
        if t.metric == "resale":
            values["resale"] = str(
                db.scalar(
                    text("select sum(expected_sale_value) from v1_purchase where " + where + dates),
                    args,
                )
            )
    if t.tool in {"get_inventory", "get_ceo_summary"} and t.day not in {
        date(2026, 11, 13),
        date(2026, 12, 3),
    }:
        if t.aged:
            where += """ and coalesce(import_date, (select min(created_at_src)
             at time zone 'Asia/Ho_Chi_Minh' from src_product p where p.run_id=:run
             and p.kiot_code=s.kiot_code and p.code=s.product_code)::date)<:end-180"""
        if t.inactive:
            where += " and import_year_label='Không còn KD'"
        if t.negative and not t.inactive:
            where += " and close_value<0"
        unit = t.metric == "quantity"
        col = "close_qty" if unit else "close_value"
        values["quantity" if unit else "inventory"] = str(
            db.scalar(text(f"select coalesce(sum({col}),0) from v1_stock s where " + where), args)
        )
    return values


def audit_plan(db: Session, e: Evidence, t: Target, run: int, actual: dict[str, str]) -> None:
    # The same branch plan appears in both DN Kiots. Check equality before folding.
    balances: dict[tuple[str, str], int] = {}
    for branch, segment, amount in db.execute(
        text("""
        select p.branch_code, x->>1, (x->>3)::bigint
        from report_snapshot_part p cross join lateral jsonb_array_elements(p.payload) x
        where p.section='plan' and p.run_id=:run and x->>0='BRANCH'
        and (:branch='' or p.branch_code=:branch)
    """),
        dict(run=run, branch=t.branch),
    ):
        assert balances.setdefault((branch, segment), amount) == amount
    fields = {f.key: f for f in e.data}
    days = monthrange(t.day.year, t.day.month)[1]
    for key, value in actual.items():
        prefix = "BUY" if key == "purchases" else "SALE"
        plans = [
            n
            for (_, seg), n in balances.items()
            if seg.startswith(prefix + "_")
            and (not t.kind or seg == prefix + "_" + t.kind)
            and n is not None
        ]
        plan = sum(plans) if plans else None
        k = "purchase" if key == "purchases" else key
        assert fields[k + "_plan"].value == (str(plan) if plan is not None else None)
        if not plan:
            assert all(fields[k + s].value is None for s in ("_month", "_pace", "_required"))
            assert k + "_gap" not in fields
            continue
        target = Decimal(plan * t.day.day) / days
        expected = {
            "_required": target.quantize(Decimal(1), rounding=ROUND_HALF_UP),
            "_gap": abs(Decimal(value) - target).quantize(Decimal(1), rounding=ROUND_HALF_UP),
            "_month": Decimal(value) / plan,
            "_pace": Decimal(value) * days / (plan * t.day.day),
        }
        for suffix, n in expected.items():
            item = fields[k + suffix]
            assert item.value is not None and Decimal(item.value) == n, (k, suffix, n, item.value)
            assert item.unit == ("%" if suffix in ("_month", "_pace") else "đ")
        label = (
            "Còn thiếu"
            if Decimal(value) < target
            else ("Đúng tiến độ" if Decimal(value) == target else "Vượt tiến độ")
        )
        assert label in fields[k + "_gap"].label


def audit_catalog(db: Session, e: Evidence, t: Target, account: str, run: int) -> None:
    if account == "thumua.hoang.demo":
        permitted = set(
            db.execute(
                text("""
            select distinct kiot_code, product_code from v1_stock
            where run_id=:r and close_qty<>0 and (branch_code,buyer_name) in (
                select branch_code,buyer_name from buyer_alias join app_user on app_user.id=user_id
                where username=:account)
        """),
                dict(r=run, account=account),
            ).tuples()
        )
        assert e.rows
        for row in e.rows:
            code, kiot, _ = row.label.split(" · ", 2)
            assert (kiot, code) in permitted
    if not t.kiot or not t.query:
        return
    args = dict(run=run, code=t.query, kiot=t.kiot)
    product = db.execute(
        text("""select base_price,cost,on_hand from src_product
        where run_id=:run and kiot_code=:kiot and code=:code"""),
        args,
    ).one_or_none()
    qty, value = db.execute(
        text("""select sum(close_qty),sum(close_value) from src_stock_line
        where run_id=:run and kiot_code=:kiot and product_code=:code"""),
        args,
    ).one()
    if not product and qty is None:
        assert not e.rows
        return
    assert product and len(e.rows) == 1
    assert e.rows[0].label.startswith(f"{t.query} · {t.kiot} · ")
    cells = {x.key: x.value for x in e.rows[0].data}
    assert cells["price"] == str(product.base_price)
    assert cells["quantity"] == str(qty if qty is not None else product.on_hand)
    if account == "sales.demo":
        assert not {"cost", "margin", "inventory"} & cells.keys()
    else:
        assert cells["cost"] == (str(product.cost) if product.cost is not None else None)
        assert cells["inventory"] == str(value or 0)


def audit_listing(db: Session, e: Evidence, run: int, *, by_price: bool) -> None:
    """Reconcile the two CEO listings against raw demo records, before pagination."""
    # Demo codes are already canonical. Include stock-only SKUs independently
    # of the catalogue service and compute the totals over all matching rows.
    result = db.execute(
        text("""
        with stock as (
            select kiot_code, product_code as code, min(product_name) as name,
                   sum(close_qty) as units, sum(close_value) as amount
            from src_stock_line where run_id=:r group by kiot_code,product_code
        ), entries as (
            select kiot_code,code,coalesce(p.name,s.name) as name,p.base_price,
                   coalesce(s.units,p.on_hand) as qty,coalesce(s.amount,0) as amount
            from (select * from src_product where run_id=:r) p
            full join stock s using (kiot_code,code)
        )
        select kiot_code,code,base_price,qty,amount,count(*) over () as matches,
               sum(qty) over () as units,sum(amount) over () as total
        from entries
        where :price or (kiot_code in ('DN_CU','DN_MOI') and qty<>0
                         and lower(unaccent(name)) like '%may lanh den%')
        order by case when :price then base_price end desc nulls last, kiot_code,code
        limit :cap
        """),
        dict(r=run, price=by_price, cap=50 if by_price else 15),
    ).all()
    assert result
    totals = {x.key: x.value for x in e.data}
    for field in ("matches", "units", "total"):
        assert totals[field] == str(result[0]._mapping[field])
    assert len(e.rows) == len(result)
    for row, item in zip(e.rows, result, strict=True):
        assert row.label.split(" · ", 2)[:2] == [item.code, item.kiot_code]
        cells = {x.key: x.value for x in row.data}
        assert cells["price"] == (str(item.base_price) if item.base_price is not None else None)
        assert cells["quantity"] == str(item.qty)
        assert cells["inventory"] == str(item.amount)
    if result[0].matches > len(result):
        assert any(f"Hiển thị {len(result)} mã đầu tiên" in w for w in e.warnings)


def audit_turns(case: dict[str, Any], turns: list[Answer], db: Session) -> None:
    assert len(turns) == len(case["turns"])
    for j, a in enumerate(turns, 1):
        outcome, parts = targets(case, j)
        assert a.outcome == outcome, (j, a.outcome, outcome)
        assert a.message.strip()
        if outcome == "fallback":
            assert a.provider == "mock" and a.notice
        if outcome in {"deny", "limited"}:
            assert not a.evidence and a.provider == "mock"
        if outcome == "deny":
            assert not a.suggestions and not a.reference
            assert not any(char.isdigit() for char in a.message)
            assert "://" not in a.message and "/quan-tri/" not in a.message
        assert len(a.evidence) == len(parts), (j, len(a.evidence), len(parts))
        for e, t in zip(a.evidence, parts, strict=True):
            run = db.execute(
                text("""select r.id from report_run r join report_snapshot s
                on s.run_id=r.id where r.data_date=:day and r.status='PUBLISHED'"""),
                dict(day=t.day),
            ).scalar_one()
            expected = source_amounts(db, t, case["account"], run)
            check_request(e, t, case["account"], run)
            if t.tool == "get_plan_progress":
                audit_plan(db, e, t, run, expected)
            if t.tool == "search_products":
                audit_catalog(db, e, t, case["account"], run)
                if case["id"] in {"HANG-050", "HANG-051"}:
                    audit_listing(db, e, run, by_price=case["id"] == "HANG-051")
            if t.tool in {"get_sales", "get_purchases", "get_inventory"} and case["account"] in {
                "ceo.demo",
                "qlcn.danang.demo",
                "admin.demo",
            }:
                assert e.href
                params = parse_qs(urlsplit(e.href).query)
                assert params["day"] == [t.day.isoformat()] and params["run_id"] == [str(run)]
                assert params.get("branch", [""]) == [t.branch or t.kiot]
            extra = {
                15: {"limit": "3"},
                51: {"limit": "50", "sort": "price"},
                55: {"photo": "False"},
                57: {"lo": "2000000", "hi": "3500000"},
            }.get(int(case["id"].split("-")[1]), {})
            for key, value in extra.items():
                assert e.filters.get(key) == value, (key, e.filters.get(key), value)
            data = {f.key: f.value for f in e.data}
            for k, v in expected.items():
                assert data.get(k) == v, (j, k, data.get(k), v)
        if not parts or outcome not in {"answer", "partial", "fallback"}:
            continue
        target = parts[0]
        if target.metric in LABELS and target.tool in {
            "get_sales",
            "get_ceo_summary",
            "get_inventory",
            "get_purchases",
        }:
            ranked = int(case["id"].split("-")[1]) in {15, 16, 26, 45}
            audit_primary(a, target.metric, rank=ranked)
        if target.tool == "get_plan_progress" and target.metric.endswith(
            ("_gap", "_pace", "_plan")
        ):
            primary = next(f for f in a.evidence[0].data if f.key == target.metric)
            assert primary.formatted in a.message and primary.label in a.message
