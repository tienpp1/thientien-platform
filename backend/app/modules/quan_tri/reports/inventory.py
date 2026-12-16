"""§8.3 IV. Một cột theo đúng bản chụp của ngày, kể cả ngày trống."""

from collections import defaultdict
from datetime import date

from ..rules.models import GROUP_NAMES
from .ceo import KINDS, Period
from .models import Column, Table
from .snapshot import Stock

type Balances = dict[tuple[str, ...], int]


def breakdown(items: list[tuple[str, Stock]], axis: str) -> Balances:
    """R69-71, C017. Tổng từ tập gốc rồi kiểm tra ngược các nhóm."""
    cells: Balances = defaultdict(int)
    cells[()] = 0
    for branch, r in items:
        name = {"year": r.year, "buyer": r.buyer, "group": GROUP_NAMES[r.group]}[axis]
        key: tuple[str, ...] = (branch, r.kind, name)
        for size in range(4):
            cells[key[:size]] += r.amount
        cells["aged",] += r.aged
    sums: Balances = defaultdict(int)
    for key, amount in cells.items():
        if key and key != ("aged",):
            sums[key[:-1]] += amount
    if any(amount != cells[key] for key, amount in sums.items()):
        raise ValueError("C017")
    return cells


def inventory(
    period: Period, history: dict[date, list[tuple[str, Stock]]], unavailable: set[date]
) -> list[Table]:
    """§8.3. W001/C073 chặn riêng phần phụ thuộc phân nhóm."""
    limits = next(iter(period.parts.values())).options.color_thresholds
    days = [period.day.replace(day=n) for n in range(period.day.day, 0, -1)]
    columns = [Column(title=d.strftime("%d/%m"), unit="day") for d in days]
    published = set(next(iter(period.parts.values())).history) | {period.day}
    result = []
    for axis, title in [
        ("year", "IV. Tồn kho theo năm nhập"),
        ("buyer", "Tồn kho theo người thu mua"),
        ("group", "Tồn kho theo nhóm sản phẩm"),
    ]:
        table = Table(
            key=axis, title=title, heading="Chi nhánh và phân loại", columns=columns, rows=[]
        )
        result.append(table)
        if axis == "group" and period.day in unavailable:
            table.note = "Chưa thể hiển thị tồn kho theo nhóm sản phẩm."
            continue
        cells = {
            d: breakdown(items, axis)
            for d, items in history.items()
            if axis != "group" or d not in unavailable
        }
        gaps = [d.strftime("%d/%m") for d in days if d in published and d not in history]
        absent = [d.strftime("%d/%m") for d in days if d not in published and d not in history]
        notes = []
        if axis == "group":
            missing = [d.strftime("%d/%m") for d in days if d in history and d in unavailable]
            if missing:
                notes.append("Chưa phát hành bảng nhóm ngày " + ", ".join(missing) + ".")
        if absent:
            notes.append("Chưa có bản phát hành trong kỳ cho ngày " + ", ".join(absent) + ".")
        if gaps:
            notes.append("Thiếu bản chụp tồn ngày " + ", ".join(gaps) + ". Cột ngày đó để trống.")
        if axis == "year":
            notes.append("Không xác định là thiếu căn cứ về năm nhập. Số âm vẫn tính vào tổng.")
        if axis == "buyer":
            notes.append("Chưa xác định là chưa rõ người thu mua. Hàng mới không chia theo người.")
        table.note = " ".join(notes)

        def add(
            label: str,
            level: int,
            key: tuple[str, ...],
            tbl: Table = table,
            data: dict[date, Balances] = cells,
        ) -> None:
            tbl.add(
                label, level, limits, *(data[d].get(key, 0) if d in data else None for d in days)
            )

        add(period.scope, 0, ())
        keys = set().union(*(set(c) for c in cells.values())) if cells else set()
        for branch, name in period.branches.items():
            if len(period.branches) > 1:
                add(name, 1, (branch,))
            for kind, label in KINDS.items():
                add(label, 2, (branch, kind))
                names = sorted(k[2] for k in keys if len(k) == 3 and k[:2] == (branch, kind))
                if axis == "group":
                    names = [n for code, n in GROUP_NAMES.items() if code != "PENDING"]
                for person in names:
                    add(person, 3, (branch, kind, person))
                    if axis == "year" and kind == "OLD" and person.endswith(" - Hàng mới"):
                        explanation = (
                            f"Ở nguồn hàng cũ Đà Nẵng, “{person}” chỉ ghi chú năm nhập. "
                            "Giá trị vẫn thuộc hàng cũ."
                        )
                        if explanation not in table.note:
                            table.note += " " + explanation
                    if axis == "year" and person == "Không còn KD":
                        table.rows[-1].caption = "Không còn kinh doanh"
                    if kind == "NEW" and person == "Hàng mới":
                        table.rows[-1].caption = (
                            "Chi tiết hàng mới" if axis == "year" else "Không chia theo người"
                        )
        if axis == "year":
            add("Trong đó trên 180 ngày", 1, ("aged",))
    return result
