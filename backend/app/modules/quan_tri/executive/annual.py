"""Word 2.2-2.5. VND and basis points only. Never round a subtotal twice."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..business.changes import invalid

CODES = ("DN", "HN", "QN", "HCM")
SEGMENTS: tuple[Literal["SALE_OLD", "SALE_NEW", "BUY_OLD", "BUY_NEW"], ...] = (
    "SALE_OLD",
    "SALE_NEW",
    "BUY_OLD",
    "BUY_NEW",
)
STEP = 50_000_000
LIMIT = 9_999_999_999_999
SEASON = [1033, 717, 785, 805, 757, 754, 822, 862, 786, 771, 877, 1031]
type Amount = Annotated[int, Field(strict=True, ge=0, le=LIMIT)]
type Subtotal = Annotated[int, Field(strict=True, ge=0, le=2 * LIMIT)]
type Rate = Annotated[int, Field(strict=True, ge=0, le=10000)]
type Month = Annotated[int, Field(strict=True, ge=1, le=12)]
type BranchCode = Literal["DN", "HN", "QN", "HCM"]


def unlocked(year: int, today: date) -> list[int]:
    return [m for m in range(1, 13) if (year, m) >= (today.year, today.month)]


def nearest(n: int, d: int) -> int:
    """ROUND_HALF_UP without a floating point intermediary."""
    return (1 if n >= 0 else -1) * ((abs(n) * 2 + d) // (2 * d))


def split(amount: int, weights: list[int], caps: list[int] | None = None) -> list[int]:
    """§2.3. Repair step rounding by largest signed deficit, stable on ties."""
    if amount < 0 or not weights or min(weights) < 0 or (caps and sum(caps) < amount):
        raise invalid("Tổng nhỏ hơn phần giữ nguyên hoặc không còn tháng để phân bổ.")
    if not sum(weights):
        if amount and len(weights) > 1:
            raise invalid("Tổng tỷ trọng bằng 0. Cần đặt cơ cấu trước khi chia.")
        return [amount] if len(weights) == 1 else [0] * len(weights)
    denominator = sum(weights)
    cap = caps or [amount] * len(weights)
    ideals = [amount * w for w in weights]
    values = [
        min(c, STEP * nearest(n, STEP * denominator)) for n, c in zip(ideals, cap, strict=True)
    ]
    while gap := amount - sum(values):
        direction = 1 if gap > 0 else -1
        candidates = [i for i, v in enumerate(values) if (v < cap[i] if gap > 0 else v > 0)]
        if not candidates:
            raise invalid("Không đủ chỗ phân bổ trong các ô đã chọn.")
        i = max(candidates, key=lambda j: direction * (ideals[j] - values[j] * denominator))
        values[i] += direction * min(STEP, abs(gap), cap[i] - values[i] if gap > 0 else values[i])
    return values


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Basis(Strict):
    branches: list[Rate] = [4000, 3000, 1500, 1500]
    old: list[Rate] = [4500, 6000, 5500, 4000]
    margin: list[Rate] = [2000, 3000, 2000, 2000]
    season: list[list[Rate]] = [SEASON.copy() for _ in CODES]

    @model_validator(mode="after")
    def validate_weights(self) -> "Basis":
        if any(len(x) != 4 for x in (self.branches, self.old, self.margin, self.season)) or any(
            len(x) != 12 for x in self.season
        ):
            raise ValueError("Cần bốn chi nhánh và 12 tháng.")
        for index, line in enumerate([self.branches, *self.season]):
            if sum(line) != 10000:
                name = CODES[index - 1] if index else "Tỷ trọng chi nhánh"
                raise invalid(f"{name} lệch {sum(line) - 10000:+} điểm cơ bản so với 100%.")
        return self


class Plan(Strict):
    cells: list[list[Amount]] = [[0] * 4 for _ in range(48)]
    basis: Basis = Field(default_factory=Basis)
    mode: Literal["basis", "direct"] = "basis"
    # Explicit adjustments remember actual mix and margin, including a zero margin.
    margins: dict[str, tuple[Subtotal, Subtotal]] = {}
    mix: dict[str, Rate] = {}

    @model_validator(mode="after")
    def shape(self) -> "Plan":
        if len(self.cells) != 48 or any(len(x) != 4 for x in self.cells):
            raise ValueError("Cần đủ 192 ô.")
        if any(sale == 0 for sale, _ in self.margins.values()):
            raise invalid("Biên không có căn cứ bán.")
        return self

    def totals(self, branch: str = "", month: int = 0) -> list[int]:
        return [
            sum(
                row[k]
                for i, row in enumerate(self.cells)
                if (not branch or CODES[i // 12] == branch) and (not month or month == i % 12 + 1)
            )
            for k in range(4)
        ]


class Edit(Strict):
    branch: BranchCode | None = None
    month: Month | None = None
    field: Literal[
        "sale",
        "buy",
        "margin",
        "sale_old",
        "sale_new",
        "buy_old",
        "buy_new",
        "sale_avg",
        "buy_avg",
        "cell",
    ]
    column: int = Field(default=0, ge=0, le=3)
    value: int = Field(strict=True, ge=-LIMIT, le=LIMIT)
    percent: bool = False
    basis: bool = False

    def indices(self) -> list[int]:
        return [
            i
            for i in range(48)
            if (not self.branch or CODES[i // 12] == self.branch)
            and (not self.month or i % 12 + 1 == self.month)
        ]

    def order(self) -> tuple[bool, int, bool]:
        return (
            bool(self.month),
            4
            if self.field == "margin"
            else (2 * int(self.field.startswith("buy")) + int(self.field.endswith(("old", "new"))))
            if self.field != "cell"
            else (1 if self.column < 2 else 3),
            bool(self.branch),
        )


def mix(plan: Plan, i: int, k: int, value: int) -> None:
    old = plan.mix.get(f"{i}:{k}", plan.basis.old[i // 12])
    plan.cells[i][k : k + 2] = split(value, [old, 10000 - old])


def remember(plan: Plan, i: int, groups: bool) -> None:
    row = plan.cells[i]
    for k in [0, 2]:
        if n := sum(row[k : k + 2]):
            plan.mix[f"{i}:{k}"] = nearest(row[k] * 10000, n)
    if sum(row[:2]):
        plan.margins[str(i)] = (sum(row[:2]), sum(row[2:]))
    for k in (0, 1):
        key = f"{i}.{k}"
        if groups and row[k]:
            plan.margins[key] = (row[k], row[k + 2])
        else:
            plan.margins.pop(key, None)


def recalc(plan: Plan, i: int) -> None:
    row = plan.cells[i]
    base = plan.margins.get(str(i), (10000, 10000 - plan.basis.margin[i // 12]))
    if any(f"{i}.{k}" in plan.margins for k in [0, 1]):
        for k in [0, 1]:
            s, p = plan.margins.get(f"{i}.{k}", base)
            row[k + 2] = nearest(row[k] * p, s) if s else 0
    else:
        mix(plan, i, 2, nearest(sum(row[:2]) * base[1], base[0]) if base[0] else 0)


def desired(e: Edit, s: int, p: int) -> int:
    n = e.value
    if e.percent:
        if e.field not in ("margin", "sale_old", "sale_new", "buy_old", "buy_new"):
            raise invalid("Chỉ dùng % cho cơ cấu hoặc LNG.")
        base = p if e.field.startswith("buy") else s
        if not base or n > 10000 or (n < 0 and e.field != "margin"):
            raise invalid("Kiểm tra tỷ lệ và tổng làm căn cứ.")
        n = nearest(base * n, 10000)
    if e.field.endswith("_avg"):
        if e.month:
            raise invalid("Bình quân áp dụng cho cả năm.")
        n *= 12
    return n


def distribute(plan: Plan, ids: list[int], k: int, amount: int, basis: bool) -> None:
    groups = [[i for i in ids if i // 12 == b] for b in range(4)]
    groups = [g for g in groups if g]

    def weight(g: list[int]) -> int:
        return sum(sum(plan.cells[i][k : k + 2]) for i in g)

    weights = [weight(g) for g in groups]
    if basis or not sum(weights):
        weights = [plan.basis.branches[g[0] // 12] for g in groups]
    if not sum(weights) and amount and len(groups) > 1:
        raise invalid("Tỷ trọng chi nhánh được chọn bằng 0.")
    for g, n in zip(groups, split(amount, weights), strict=True):
        b = g[0] // 12
        w = [weight([i]) for i in g]
        if basis or not sum(w):
            w = [plan.basis.season[b][i % 12] for i in g]
        if not sum(w) and n and len(g) > 1:
            raise invalid("Tỷ trọng mùa vụ của các tháng chọn bằng 0.")
        values = split(n, w)
        buys = split(nearest(n * (10000 - plan.basis.margin[b]), 10000), values)
        for i, v, buy in zip(g, values, buys, strict=True):
            if (
                basis
                and k == 0
                and not any(key in plan.margins for key in (str(i), f"{i}.0", f"{i}.1"))
            ):
                plan.mix.pop(f"{i}:0", None)
                plan.mix.pop(f"{i}:2", None)
                mix(plan, i, 0, v)
                mix(plan, i, 2, buy)
                for key in (str(i), f"{i}.0", f"{i}.1"):
                    plan.margins.pop(key, None)
            else:
                mix(plan, i, k, v)
                if k == 0:
                    recalc(plan, i)
                else:
                    remember(plan, i, False)


def change(original: Plan, months: list[int], edits: list[Edit]) -> Plan:
    """§2.5. Apply a batch on a copy and read back every requested cell."""
    plan = original.model_copy(deep=True)
    for e in sorted(edits, key=Edit.order):
        ids = e.indices()
        active = [i for i in ids if i % 12 + 1 in months]
        if not active:
            raise invalid("Không có tháng được chọn hoặc kỳ đã khóa.")
        fixed = [i for i in ids if i not in active]
        cells = plan.cells
        a, b, c, d = plan.totals(e.branch or "", e.month or 0)
        n = desired(e, a + b, c + d)
        if n < 0 and e.field != "margin":
            raise invalid("Tiền kế hoạch không được âm.")
        if e.field == "cell":
            if len(ids) != 1:
                raise invalid("Chọn chi nhánh và tháng của ô.")
            i = active[0]
            cells[i][e.column] = n
            if e.column < 2:
                recalc(plan, i)
            remember(plan, i, True)
        elif e.field.endswith(("old", "new")):
            k = 2 if e.field.startswith("buy") else 0
            j = k + int(e.field.endswith("new"))
            caps = [sum(cells[i][k : k + 2]) for i in active]
            quota = split(n - sum(cells[i][j] for i in fixed), caps, caps)
            for i, v, cap in zip(active, quota, caps, strict=True):
                cells[i][j], cells[i][j ^ 1] = v, cap - v
                remember(plan, i, True)
        else:
            k = 0 if e.field.startswith("sale") else 2
            if e.field == "margin":
                n = a + b - n
            if plan.mode == "direct" and not e.branch and k == 0:
                raise invalid("Chế độ chi tiết tự cộng doanh thu công ty.")
            distribute(plan, active, k, n - sum(sum(cells[i][k : k + 2]) for i in fixed), e.basis)
    for pos, e in enumerate(edits, 1):
        values = plan.totals(e.branch or "", e.month or 0)
        s, p = sum(values[:2]), sum(values[2:])
        actual = {
            "sale": s,
            "buy": p,
            "sale_old": values[0],
            "sale_new": values[1],
            "buy_old": values[2],
            "buy_new": values[3],
            "margin": s - p,
            "cell": values[e.column],
            "sale_avg": s,
            "buy_avg": p,
        }
        if actual[e.field] != desired(e, s, p):
            raise invalid(f"Điều chỉnh {pos} mâu thuẫn. Kiểm tra tổng và chi tiết.")
    if any(v > LIMIT for row in plan.cells for v in row):
        raise invalid("Ô kế hoạch vượt 9.999.999.999.999 đồng.")
    return Plan.model_validate(plan.model_dump())
