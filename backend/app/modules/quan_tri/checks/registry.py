"""§14. Mỗi hàm trả số sai lệch. Không truy cập DB hay tự tính lại quy tắc M2."""

from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations
from typing import Any

from ..pipeline.build_v1 import Projection, Rows
from ..rules.engine import Catalog
from ..rules.prices import product_key
from ..rules.reconciliation import Cells, Fact, differences, report_rows, roll_up, totals
from ..sources.base import SourceBundle

BLOCK = tuple(f"C{i:03}" for i in (*range(1, 18), 19, 22))


@dataclass
class Gate:
    errors: Counter[str] = field(default_factory=Counter)
    payload: dict[str, Any] = field(default_factory=dict)
    missing_source: bool = False

    @property
    def failed(self) -> set[str]:
        return {c for c, n in self.errors.items() if n}

    def finish(self) -> None:
        self.errors["C022"] = c022(self.errors, self.missing_source)

    def records(self, run_id: int) -> list[dict[str, Any]]:
        rows = []
        for code in (*BLOCK, "C073", "W001", "W002", "W003"):
            level = "BLOCK" if code in BLOCK else "GROUP_BLOCK" if code == "C073" else "WARN"
            if code == "W003" and self.missing_source:
                level = "BLOCK"
            status = ("WARN" if level == "WARN" else "FAIL") if self.errors[code] else "PASS"
            rows.append(
                dict(
                    run_id=run_id,
                    code=code,
                    level=level,
                    status=status,
                    detail={"differences": self.errors[code]},
                )
            )
        return rows


@dataclass(frozen=True)
class Line:
    kiot: str
    code: str
    kind: str
    buyer: str | None
    year: str
    origin: str | None
    reference: str

    @property
    def key(self) -> tuple[str, str]:
        return product_key(self.kiot, self.code)


@dataclass
class Readings:
    source_counts: Cells
    v1_counts: Cells
    bought: Cells
    stored: Cells
    sold: Cells
    rows: dict[str, Rows] = field(default_factory=dict)
    lines: dict[str, list[Line]] = field(default_factory=dict)


def delta(a: Cells, b: Cells) -> int:
    return len(differences(a, b))


def c001(db: Readings) -> int:
    """C001. Số dòng và giá trị theo Kiot và nguồn, gồm cả điều chuyển."""
    return delta(db.source_counts, db.v1_counts)


def c002(buy: list[Fact], cells: Cells) -> int:
    """C002. Thu mua theo chi nhánh và loại."""
    return delta(totals(buy, ("branch", "kind")), roll_up(cells, (0, 1)))


def c003(old: list[Fact], cells: Cells) -> int:
    """C003. Mua cũ, kể cả người chưa xác định."""
    return delta(totals(old, ("branch", "buyer", "year")), roll_up(cells, (0, 2, 3)))


def mismatch(a: Rows, b: Rows) -> int:
    return sum(a.get(key) != b.get(key) for key in a.keys() | b.keys())


def c004(output: Projection, db: Readings) -> int:
    """C004. Mọi tham chiếu và mọi cột mua, gồm dấu vết R22."""
    return mismatch(output.purchase, db.rows["purchase"])


def c005(new: list[Fact], cells: Cells) -> int:
    """C005. Mua mới theo NCC."""
    return delta(totals(new, ("branch", "supplier")), roll_up(cells, (0, 4)))


def c006(buy: list[Fact], old: Cells, new: Cells) -> int:
    """C006. Người hoặc NCC theo loại, gom cả tên mới."""
    return delta(
        totals(buy, ("branch", "buyer_or_supplier", "kind")),
        roll_up(old, (0, 2, 1)) | roll_up(new, (0, 4, 1)),
    )


def c007(stock: list[Fact], cells: Cells) -> int:
    """C007. Tồn theo chi nhánh và loại."""
    return delta(totals(stock, ("branch", "kind")), roll_up(cells, (0, 1)))


def c008(old: list[Fact], cells: Cells) -> int:
    """C008. Tồn cũ theo năm và người."""
    return delta(totals(old, ("branch", "year", "buyer")), roll_up(cells, (0, 2, 3)))


def c009(output: Projection, db: Readings) -> int:
    """C009. Kiểm từng dòng tồn, giữ nhãn năm đặc biệt."""
    return mismatch(output.stock, db.rows["stock"])


def c010(sale: list[Fact], output: Projection, db: Readings) -> int:
    """C010. Dòng bán và trạng thái 02a, 02b theo loại."""
    return mismatch(output.sale, db.rows["sale"]) + delta(
        totals(sale, ("branch", "status", "kind")), roll_up(db.sold, (0, 2, 3))
    )


def c011(sale: list[Fact], cells: Cells) -> int:
    """C011. Bán theo nhân viên và trạng thái."""
    return delta(totals(sale, ("branch", "seller", "status")), roll_up(cells, (0, 1, 2)))


def c012(sale: list[Fact], cells: Cells) -> int:
    """C012. Phân bổ bốn chiều, giữ cả phiếu âm."""
    return delta(totals(sale, ("branch", "seller", "status", "kind")), cells)


def c013(db: Readings) -> int:
    """C013. Mọi phân hệ phải cùng loại cho một khóa."""
    kinds: dict[tuple[str, ...], str] = {}
    conflicts = 0
    for lines in db.lines.values():
        for row in lines:
            # R33. Khi mã trống, nhận diện từng dòng bằng tham chiếu gốc.
            key = row.key
            identity: tuple[str, ...] = key if key[1] else (*key, row.reference)
            conflicts += kinds.setdefault(identity, row.kind) != row.kind
    return conflicts


def c014(db: Readings) -> int:
    """C014. R32 lấy NCC theo dòng mua, §6.5.10 ưu tiên nhãn ngừng kinh doanh."""
    bought: dict[tuple[str, str], set[Line]] = {}
    for row in db.lines["purchase"]:
        if row.kind == "OLD":
            bought.setdefault(row.key, set()).add(row)
    return sum(
        (b.origin != "supplier" and b.buyer != s.buyer)
        or (s.year != "Không còn KD" and b.year != s.year)
        for s in db.lines["stock"]
        if s.kind == "OLD"
        for b in bought.get(s.key, ())
    )


def c015(buy: list[Fact], stock: list[Fact], sale: list[Fact], db: Readings) -> int:
    """C015. Các chỉ tiêu lũy kế dùng trong bản chụp M3."""
    kinds = ("branch", "kind")
    return (
        delta(totals(buy, kinds), roll_up(db.bought, (0, 1)))
        + delta(totals(stock, kinds), roll_up(db.stored, (0, 1)))
        + delta(totals(sale, kinds), roll_up(db.sold, (0, 3)))
        + delta(totals(sale, ("branch", "status", "kind")), roll_up(db.sold, (0, 2, 3)))
    )


def c016(errors: Counter[str], buy: list[Fact], cells: Cells) -> int:
    """C016. E020, gồm cả NCC theo loại, không dựa vào tổng một chiều."""
    return (
        errors["C003"]
        + errors["C008"]
        + errors["C012"]
        + delta(totals(buy, ("branch", "supplier", "kind")), roll_up(cells, (0, 4, 1)))
    )


def c017(groups: list[tuple[list[Fact], tuple[str, ...], Cells]]) -> int:
    """C017. Cộng ngược đến mọi tổng cha, kể cả từng chiều và tổng công ty."""
    errors = 0
    for rows, dims, actual in groups:
        direct = totals(rows, dims)
        for size in range(len(dims)):
            for subset in combinations(range(len(dims)), size):
                errors += delta(roll_up(direct, subset), roll_up(actual, subset))
    return errors


def c019(blocks: Counter[str]) -> int:
    """C019. M2 giữ lỗi từ mã ngay cả khi đổi nhãn."""
    return blocks["C019"]


def c022(errors: Counter[str], missing: bool) -> int:
    """C022. Chặn toàn cục. Chỉ tiêu M3 đều nguyên đồng, kiểm hiển thị ở M4."""
    return int(missing) + sum(bool(errors[c]) for c in BLOCK if c != "C022")


def c073(blocks: Counter[str]) -> int:
    """C073. Chặn riêng báo cáo phụ thuộc nhóm sản phẩm."""
    return blocks["C073"]


def evaluate(
    bundles: list[SourceBundle],
    output: Projection,
    catalog: Catalog,
    include_internal: bool,
    db: Readings,
) -> Gate:
    """§7, §14. Đầu vào là dòng nguồn theo M2 và số đo độc lập từ V1."""
    report = report_rows(output.source, internal_purchase_in_thu_mua=include_internal)
    buy = [f for f in report if f.line.source == "PURCHASE"]
    stock = [f for f in report if f.line.source == "STOCK"]
    sale = [f for f in report if f.line.source in ("02a", "02b")]
    old = [f for f in buy if f.result.cu_moi == "OLD"]
    new = [f for f in buy if f.result.cu_moi == "NEW"]
    inventory = [f for f in stock if f.result.cu_moi == "OLD"]
    bought_old = {k: v for k, v in db.bought.items() if k[1] == "OLD"}
    bought_new = {k: v for k, v in db.bought.items() if k[1] == "NEW"}
    stored_old = {k: v for k, v in db.stored.items() if k[1] == "OLD"}
    gate = Gate()
    err = gate.errors
    err["C001"] = c001(db)
    err["C002"] = c002(buy, db.bought)
    err["C003"] = c003(old, bought_old)
    err["C004"] = c004(output, db)
    err["C005"] = c005(new, bought_new)
    err["C006"] = c006(buy, bought_old, bought_new)
    err["C007"] = c007(stock, db.stored)
    err["C008"] = c008(inventory, stored_old)
    err["C009"] = c009(output, db)
    err["C010"] = c010(sale, output, db)
    err["C011"] = c011(sale, db.sold)
    err["C012"] = c012(sale, db.sold)
    err["C013"] = c013(db)
    err["C014"] = c014(db)
    err["C015"] = c015(buy, stock, sale, db)
    err["C016"] = c016(err, buy, db.bought)
    err["C017"] = c017(
        [
            (old, ("branch", "buyer", "year"), roll_up(bought_old, (0, 2, 3))),
            (buy, ("branch", "supplier", "kind"), roll_up(db.bought, (0, 4, 1))),
            (new, ("branch", "supplier"), roll_up(bought_new, (0, 4))),
            (inventory, ("branch", "year", "buyer"), roll_up(stored_old, (0, 2, 3))),
            (stock, ("branch", "kind"), roll_up(db.stored, (0, 1))),
            (sale, ("branch", "seller", "status", "kind"), db.sold),
        ]
    )
    blocks: Counter[str] = Counter()
    pending = set()
    for key, entry in catalog.items():
        blocks.update(entry.result.blocks)
        if entry.result.product_group == "PENDING":
            pending.add(key)
    for fact in output.source:
        blocks.update(fact.result.blocks)
        if fact.result.product_group == "PENDING":
            pending.add(product_key(fact.line.kiot, fact.line.code))
    err["C019"] = c019(blocks)
    err["C073"] = c073(blocks)
    err["W001"] = len(pending)
    err["W002"] = sum(not b.returns_complete for b in bundles)
    err["W003"] = sum(b.stale for b in bundles)
    gate.payload = {
        "group_stock_available": not (err["C073"] or err["W001"]),
        "internal_purchase_in_thu_mua": include_internal,
        "purchase": [[*k, v] for k, v in sorted(roll_up(db.bought, (0, 1)).items())],
        "stock": [[*k, v] for k, v in sorted(roll_up(db.stored, (0, 1)).items())],
        "sale": [[*k, v] for k, v in sorted(roll_up(db.sold, (0, 2, 3)).items())],
    }
    gate.finish()
    return gate
