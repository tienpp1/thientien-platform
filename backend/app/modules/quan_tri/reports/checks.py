"""§14. Đối chiếu đầu ra thật sau khi dựng hàng và cột."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date

from ..checks.registry import Gate
from .ceo import Period
from .inventory import inventory
from .models import Row
from .snapshot import Part


def subtotal(row: Row, children: Iterable[Row], indices: tuple[int, ...]) -> int:
    """C017. Đọc lại chính các cột trình bày, gồm nhóm cuối có giá trị âm."""
    lines = list(children)
    errors = 0
    for index in indices:
        cells = [child.values[index] for child in lines]
        value = None if None in cells else sum(x for x in cells if x is not None)
        errors += row.values[index] != value
    return errors


def check_output(gate: Gate, day: date, parts: dict[str, Part]) -> None:
    """C015-C017. Bản nháp phải khớp V1 theo mọi chi nhánh, loại và trạng thái."""
    branches = {p.branch: p.branch for p in parts.values()}
    period = Period(day, parts, branches, "Tổng công ty", {}, True)
    progress, tables = period.tables()
    detail, buy, _, sales, _ = tables
    expected: dict[tuple[str, str, str], int] = defaultdict(int)
    for branch, status, kind, value in gate.payload["sale"]:
        expected[branch, kind, status] = value
    for branch, kind, value in gate.payload["purchase"]:
        expected[branch, kind, "purchase"] = value
    for branch, kind, value in gate.payload["stock"]:
        expected[branch, kind, "stock"] = value
    err = gate.errors
    for i, p in enumerate(progress):
        segment = detail.rows[i * 6 : i * 6 + 6]
        err["C017"] += subtotal(segment[0], segment[1:3], (2, 3, 4))
        err["C017"] += subtotal(segment[3], segment[4:], (4,))
        if p.label not in branches:
            continue
        for j, kind in enumerate(("NEW", "OLD"), 1):
            for status, column in (("COMPLETED", 4), ("PENDING", 3)):
                err["C015"] += segment[j].values[column] != expected[p.label, kind, status]
            err["C015"] += segment[3 + j].values[4] != expected[p.label, kind, "purchase"]
    for table, level, indices in (
        (buy, 2, (2, 3)),
        (sales, 1 if len(branches) > 1 else 0, (2, 3, 4)),
    ):
        parent = None
        children: list[Row] = []
        for row in table.rows:
            if row.level == 3:
                children.append(row)
            else:
                if parent is not None and children:
                    err["C017"] += subtotal(parent, children, indices)
                parent = row if row.level == level else None
                children = []
        if parent is not None and children:
            err["C017"] += subtotal(parent, children, indices)
    items = [(p.branch, s) for p in parts.values() for s in p.stock]
    groups = set() if gate.payload["group_stock_available"] else {day}
    for table in inventory(period, {day: items}, groups):
        current = next(iter(branches))
        for row in table.rows:
            if row.level == 1:
                current = row.label
            if row.level == 2:
                kind = "NEW" if row.label == "Hàng mới" else "OLD"
                err["C015"] += row.values[0] != expected[current, kind, "stock"]
    gate.finish()
