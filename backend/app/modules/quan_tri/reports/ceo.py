"""§7, §8.2-3. Lũy kế đúng một lần phát hành."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.core.money import safe_ratio

from .models import Allocation, Column, Metric, Progress, Table, metric
from .snapshot import Part, Purchase, Sale

type Plans = dict[tuple[str, str, str, str], int]
KINDS = {"NEW": "Hàng mới", "OLD": "Hàng cũ"}


def columns(*titles: str) -> list[Column]:
    return [
        Column(
            title=t,
            unit="ratio" if t.startswith("%") or t == "LNG" else "vnd",
            highlight="tiến độ" in t,
        )
        for t in titles
    ]


def total(values: Iterable[int | None]) -> int | None:
    """§10. Thiếu thành phần thì không có tổng kế hoạch đầy đủ."""
    result = 0
    for value in values:
        if value is None:
            return None
        result += value
    return result


def partition[T](items: Iterable[T], key: Callable[[T], str]) -> dict[str, list[T]]:
    groups: dict[str, list[T]] = defaultdict(list)
    for item in items:
        groups[key(item)].append(item)
    return dict(sorted(groups.items()))


def allocations(plans: Plans, branches: dict[str, str]) -> list[Allocation]:
    """§10. Phân bổ trừ chỉ tiêu cùng phạm vi. Thu mua cá nhân chỉ có hàng cũ."""
    rows = []
    for code, name in branches.items():
        for role, segment, kinds in (
            ("SELLER", "SALE", ("SALE_OLD", "SALE_NEW")),
            ("BUYER", "BUY", ("BUY_OLD",)),
        ):
            target = total(plans.get((code, "BRANCH", kind, "")) for kind in kinds)
            people = [v for (b, r, s, _), v in plans.items() if (b, r, s) == (code, role, segment)]
            if people and target is not None:
                assigned = sum(people)
                rows.append(
                    Allocation(
                        branch=name,
                        segment="BUY" if role == "BUYER" else "SALE",
                        target=Decimal(target),
                        assigned=Decimal(assigned),
                        difference=Decimal(assigned - target),
                    )
                )
    return rows


def plan_warnings(plans: Plans, branches: dict[str, str]) -> list[str]:
    """§10. Cảnh báo phân bổ, giữ đúng mục tiêu chi nhánh cho KPI."""
    differences = [
        f"{row.branch} ({'bán' if row.segment == 'SALE' else 'thu mua cũ'})"
        for row in allocations(plans, branches)
        if row.difference
    ]
    return (
        ["Kế hoạch nhân viên khác kế hoạch chi nhánh ở " + ", ".join(differences) + "."]
        if differences
        else []
    )


@dataclass
class Period:
    day: date
    parts: dict[str, Part]
    branches: dict[str, str]
    scope: str
    plans: Plans
    see_margin: bool

    def tables(self) -> tuple[list[Progress], list[Table]]:
        """E017, E023, E025. Mỗi cấp tính từ toàn bộ dòng có trong phạm vi."""
        opts = next(iter(self.parts.values())).options
        limits = opts.color_thresholds
        names = [
            "Kế hoạch tháng",
            "Cần đạt",
            "DT dự kiến",
            "Đơn chưa hoàn thành",
            "Hoàn thành",
            "% dự kiến / KH",
            "% đạt / KH",
            "% dự kiến / tiến độ",
            "% đạt / tiến độ",
        ]
        detail = Table(
            key="detail",
            title="I. Mua bán",
            heading="Phạm vi và mảng",
            columns=columns(*names),
            rows=[],
        )
        margin = ["Tiền bán dự kiến", "LNG"] if self.see_margin else []
        buy = Table(
            key="purchase",
            title="II. Thu mua",
            heading="Thu mua / NCC",
            columns=columns(*names[:2], "Tiền mua", *margin, *[names[i] for i in (6, 8)]),
            rows=[],
        )
        # TODO(verify) §25.5. Chưa có công thức, giữ trống nếu bật.
        extra = ["DT bán tồn kho dự kiến"] if opts.show_stock_sales_forecast else []
        sales = Table(
            key="sales",
            title="III. Bán hàng",
            heading="Nhân viên bán hàng",
            columns=columns(*names, *extra),
            rows=[],
            note="Chưa xác nhận công thức DT bán tồn kho." if extra else "",
        )
        transfers = Table(
            key="transfers",
            title="Điều chuyển nội bộ đã loại khỏi doanh thu",
            heading="Nơi chuyển · Nhân viên · Nơi nhận",
            columns=columns("Hoàn thành", "Đơn chưa hoàn thành", "DT dự kiến"),
            rows=[],
        )
        incoming = Table(
            key="incoming",
            title="Nhập nội bộ",
            heading="Chi nhánh",
            columns=columns("Tiền nhập"),
            rows=[],
            note="Đã cộng vào thu mua."
            if next(iter(self.parts.values())).include_internal
            else "Đã loại khỏi thu mua.",
        )
        progress = []

        def sale_row(
            tbl: Table, label: str, level: int, lines: list[Sale], plan: int | None
        ) -> tuple[Metric, Metric]:
            """§8.2. Cả trả âm và đơn chờ theo trạng thái nguồn."""
            done = sum(r.amount for r in lines if r.status == "COMPLETED")
            waiting = sum(r.amount for r in lines if r.status == "PENDING")
            current = metric(self.day, done, plan, limits)
            future = metric(self.day, done + waiting, plan, limits)
            tbl.add(
                label,
                level,
                limits,
                current.plan,
                current.target,
                future.actual,
                waiting,
                done,
                future.month,
                current.month,
                future.pace,
                current.pace,
                *([None] if tbl is sales and extra else []),
            )
            return current, future

        def buy_row(label: str, level: int, lines: list[Purchase], plan: int | None) -> Metric:
            """§8.2. Tính lại biên từ tiền, không cộng tỷ lệ con."""
            paid = sum(r.net for r in lines)
            m = metric(self.day, paid, plan, limits)
            expected = total(r.expected for r in lines)
            lng = None if expected is None else safe_ratio(expected - paid, expected)
            buy.add(
                label,
                level,
                limits,
                m.plan,
                m.target,
                paid,
                *([expected, lng] if margin else []),
                m.month,
                m.pace,
            )
            if level < 3:
                detail.add(
                    label if level == 2 else label + " · B. Mua hàng",
                    level,
                    limits,
                    m.plan,
                    m.target,
                    None,
                    0,
                    paid,
                    None,
                    m.month,
                    None,
                    m.pace,
                )
                if level != 2:
                    detail.rows[-1].caption = label + " · B. Thu mua"
            return m

        scopes: list[tuple[str | None, str]] = list(self.branches.items())
        if len(scopes) > 1:
            scopes.insert(0, (None, self.scope))
        for branch, label in scopes:
            keys = list(self.branches) if branch is None else [branch]
            parts = [p for p in self.parts.values() if p.branch in keys]
            selling = [r for p in parts for r in p.sales if not r.destination]
            buying = [b for p in parts for b in p.purchases if not b.internal or p.include_internal]
            level = 0 if len(keys) == len(self.branches) else 1

            def target(segment: str, kind: str = "", codes: list[str] = keys) -> int | None:
                return total(
                    self.plans.get((k, "BRANCH", segment + "_" + c, ""))
                    for k in codes
                    for c in ([kind] if kind else KINDS)
                )

            done, forecast = sale_row(
                detail, label + " · A. Bán hàng", level, selling, target("SALE")
            )
            for kind, title in KINDS.items():
                sale_row(
                    detail, title, 2, [s for s in selling if s.kind == kind], target("SALE", kind)
                )
            paid = buy_row(label, level, buying, target("BUY"))
            for kind, title in KINDS.items():
                lines = [b for b in buying if b.kind == kind]
                buy_row(title, 2, lines, target("BUY", kind))
                if branch:
                    grouped = partition(lines, lambda x: x.buyer if x.kind == "OLD" else x.supplier)
                    for person, items in grouped.items():
                        plan = (
                            self.plans.get((branch, "BUYER", "BUY", person))
                            if kind == "OLD"
                            else None
                        )
                        buy_row(person or "Chưa xác định", 3, items, plan)
                    if sum(x.net for batch in grouped.values() for x in batch) != sum(
                        x.net for x in lines
                    ):
                        raise ValueError("C017")
            sale_row(sales, label, level, selling, target("SALE"))
            progress.append(Progress(label=label, completed=done, forecast=forecast, purchase=paid))
            if branch:
                for name, rows in partition(selling, lambda x: x.seller).items():
                    sale_row(
                        sales,
                        name or "Chưa xác định",
                        3,
                        rows,
                        self.plans.get((branch, "SELLER", "SALE", name)),
                    )
                receipts = [b.net for p in parts for b in p.purchases if b.internal]
                if receipts:
                    incoming.add(label, 1, limits, sum(receipts))
                movements = [s for p in parts for s in p.sales if s.destination]
                for seller, orders in partition(movements, lambda x: x.seller).items():
                    for dest, orders_to in partition(orders, lambda x: x.destination).items():
                        dest_name = self.branches.get(dest, "Ngoài phạm vi")
                        amount = sum(r.amount for r in orders_to if r.status == "COMPLETED")
                        pending = sum(r.amount for r in orders_to if r.status == "PENDING")
                        transfers.add(
                            f"{label} · {seller} · {dest_name}",
                            1,
                            limits,
                            amount,
                            pending,
                            amount + pending,
                        )
        if any(r.expected is None for p in self.parts.values() for r in p.purchases):
            buy.note = "Thiếu giá bán. Tiền bán dự kiến và LNG của nhóm thiếu giá để trống."
        if len(progress) > 1:
            for attr in ("completed", "forecast", "purchase"):
                if getattr(progress[0], attr).actual != sum(
                    getattr(p, attr).actual for p in progress[1:]
                ):
                    raise ValueError("C017")
        return progress, [detail, buy, incoming, sales, transfers]
