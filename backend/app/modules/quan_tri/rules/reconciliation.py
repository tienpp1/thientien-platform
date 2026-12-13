"""§5.1, §7, §8.2, §14. Đối chiếu các dòng và ô tổng hợp bằng số nguyên đồng."""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import NamedTuple

from .models import Classification, RuleLine
from .normalize import clean

type Key = tuple[str, ...]
type Cells = dict[Key, int]


@dataclass(frozen=True)
class Fact:
    line: RuleLine
    result: Classification
    value: int

    def key(self, by: tuple[str, ...]) -> Key:
        row, result = self.line, self.result
        supplier = clean(row.supplier)
        fields = {
            "source": row.source,
            "kiot": row.kiot,
            "branch": result.branch_code,
            "kind": result.cu_moi,
            "buyer": result.buyer_name,
            "supplier": supplier,
            "buyer_or_supplier": result.buyer_name if result.cu_moi == "OLD" else supplier,
            "year": result.import_year_label,
            "seller": result.seller_name,
            "status": result.status,
        }
        key = []
        for dimension in by:
            value = fields.get(dimension)
            if value is None:
                raise ValueError(f"Chiều đối chiếu không hợp lệ cho dòng này: {dimension}")
            key.append(value)
        return tuple(key)


def facts(lines: Sequence[RuleLine], results: Sequence[Classification]) -> tuple[Fact, ...]:
    """C001. Giữ cả nội bộ, phiếu trả âm và mua/bán bằng 0. Tồn chỉ lấy cuối kỳ khác 0."""
    source = []
    for row, result in zip(lines, results, strict=True):
        if row.source == "PURCHASE":
            if row.net_value is None:
                raise ValueError("C001: Thiếu net_value theo nhà cung cấp.")
            value = row.net_value
        elif row.source == "STOCK":
            if "close_value" not in row.model_fields_set:
                raise ValueError("C001: Thiếu close_value cuối kỳ.")
            if row.close_value == 0:
                continue
            value = row.close_value
        elif row.source in ("02a", "02b"):
            if "amount" not in row.model_fields_set:
                raise ValueError("C001: Thiếu amount của dòng bán.")
            value = row.amount
        else:
            raise ValueError("Danh mục sản phẩm không phải dòng giao dịch hoặc tồn.")
        source.append(Fact(row, result, value))
    return tuple(source)


def report_rows(
    source: Iterable[Fact], *, internal_purchase_in_thu_mua: bool = False
) -> tuple[Fact, ...]:
    """§7. TODO(verify): xác nhận loại nhập nội bộ khỏi Thu mua."""
    return tuple(
        fact
        for fact in source
        if not fact.line.is_internal
        or fact.line.source == "STOCK"
        or (fact.line.source == "PURCHASE" and internal_purchase_in_thu_mua)
    )


def _sum_cells(pairs: Iterable[tuple[Key, int]]) -> Cells:
    result: Cells = {}
    for key, value in pairs:
        if type(value) is not int:
            raise TypeError("Số tiền phải là số nguyên đồng.")
        result[key] = result.get(key, 0) + value
    return result


def totals(rows: Iterable[Fact], by: tuple[str, ...]) -> Cells:
    """C002-C012. Tính trực tiếp từ mọi dòng, kể cả nhóm mới phát sinh."""
    return _sum_cells((row.key(by), row.value) for row in rows)


def roll_up(cells: Mapping[Key, int], positions: tuple[int, ...]) -> Cells:
    """C017. Cộng ngược các ô con theo các chiều của cấp cha."""
    return _sum_cells((tuple(key[i] for i in positions), value) for key, value in cells.items())


def differences(
    expected: Mapping[Key, int], actual: Mapping[Key, int]
) -> dict[Key, tuple[int | None, int | None]]:
    """C016. Trả từng ô sai theo cả hai chiều. None là thiếu khóa, phân biệt với 0 đồng."""
    for table in (expected, actual):
        if any(type(value) is not int for value in table.values()):
            raise TypeError("Số tiền phải là số nguyên đồng.")
    return {
        key: (expected.get(key), actual.get(key))
        for key in sorted(expected.keys() | actual.keys())
        if expected.get(key) != actual.get(key)
    }


class SalesTotals(NamedTuple):
    completed: int
    pending: int
    forecast: int


@dataclass(frozen=True)
class SalesSummary:
    company: SalesTotals
    branches: dict[str, SalesTotals]


def sales_summary(source: Iterable[Fact]) -> SalesSummary:
    """§8.2. Tính doanh thu công ty và từng chi nhánh, giữ phiếu trả đúng dấu."""
    sales = [row for row in report_rows(source) if row.line.source in ("02a", "02b")]
    cells = totals(sales, ("branch", "status"))

    def summary(values: Cells, prefix: Key = ()) -> SalesTotals:
        completed = values.get((*prefix, "COMPLETED"), 0)
        pending = values.get((*prefix, "PENDING"), 0)
        return SalesTotals(completed, pending, completed + pending)

    return SalesSummary(
        company=summary(totals(sales, ("status",))),
        branches={branch: summary(cells, (branch,)) for (branch,) in sorted(roll_up(cells, (0,)))},
    )
