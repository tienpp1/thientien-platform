"""R7, R16, R18, R21-23, R26-32, R40, R45-46."""

import re
from dataclasses import dataclass

from .models import RuleConfig, RuleLine
from .normalize import clean, fold, parse_ddmmyy, words


@dataclass(frozen=True)
class Prefix:
    code: str
    buyer: str
    tail: str

    @property
    def digits(self) -> str:
        match = re.match(r"[0-9]{4,}", self.tail)
        return match[0] if match else ""

    @property
    def clear_year(self) -> int | None:
        """R22. Chỉ ngày có thực hoặc năm 20YY rõ ràng mới có thể đổi nguồn."""
        digits = self.digits
        if len(digits) == 4 and digits.startswith("20"):
            year = int(digits)
        elif day := parse_ddmmyy(digits):
            year = day.year
        else:
            return None
        return year if year >= 2018 else None


@dataclass(frozen=True)
class Buyer:
    name: str
    source: str
    warnings: tuple[str, ...] = ()


def transfer_prefix(code: str, config: RuleConfig) -> str:
    """R7.0. Một tiền tố điều chuyển không thể đồng thời là tên thu mua."""
    return max((p for p in config.transfer_prefixes if code.startswith(p)), key=len, default="")


def prefix(text: str, table: dict[str, str], branch: str, config: RuleConfig) -> Prefix | None:
    """R23, R31, C020. Tách token trọn vẹn trước số hoặc dấu phân cách."""
    value = clean(text).upper()
    transfer = transfer_prefix(value, config)
    if transfer:
        if branch != "HCM" or transfer != "HCM":
            return None
        value = value.removeprefix(transfer).lstrip("- ")
    match = re.match(r"([A-Z]+)(?=[0-9 -]|$)", value)
    if not match or match[1] not in table:
        return None
    tail = value[match.end() :]
    if re.match(r"[0-9]{1,5}[A-Z]+[0-9]", tail):
        return None  # R23. SKU chữ số xen kẽ, ví dụ A16018xv0.
    return Prefix(match[1], table[match[1]], tail)


def supplier_buyer(supplier: str, table: dict[str, str]) -> str | None:
    """R30. Chỉ dùng NCC nhận diện được duy nhất một tên trong bảng."""
    parts = re.split(r"\s*[-/,;&+]\s*", supplier)
    names = {fold(name) for name in parts}
    buyers = {person for person in table.values() if fold(person) in names}
    return next(iter(buyers)) if len(buyers) == 1 else None


def category_buyer(category: str, table: dict[str, str], branch: str) -> Buyer | None:
    """R18, R40, R45. Nhận tên riêng có hậu tố chi nhánh, không sinh tiền tố."""
    for part in reversed(category.split(">>")):
        value = clean(part)
        name, sep, unit = value.rpartition("-")
        scoped = bool(sep and unit.strip().upper() == branch)
        candidate = name.strip() if scoped else value
        for buyer in table.values():
            if fold(candidate) == fold(buyer):
                return Buyer(buyer, "category")
        if (
            scoped
            and candidate
            and all(token.isalpha() and token[0].isupper() for token in candidate.split())
            and words(candidate) not in {"noi that gia dinh", "ban ghe cafe", "hang moi", "hang cu"}
        ):
            return Buyer(candidate, "category", ("BUYER_NOT_IN_PREFIX_TABLE",))
    return None


def resolve_buyer(
    row: RuleLine,
    code: Prefix | None,
    name: Prefix | None,
    branch: str,
    config: RuleConfig,
    table_key: str,
) -> Buyer:
    """§6.4. NCC được xét theo từng dòng mua kể cả khi trùng mã hàng."""
    warnings = []
    if code and name and code.buyer != name.buyer:
        warnings.append("BUYER_CODE_NAME_MISMATCH")
        if name.clear_year is not None:
            code = None
    selected = code or name
    if selected:
        if selected.code in config.unconfirmed_prefixes.get(table_key, ()):
            warnings.append("PREFIX_NEEDS_CONFIRM")
        return Buyer(selected.buyer, "code" if code else "name", tuple(warnings))
    table = config.buyer_prefix[table_key]
    if row.source == "PURCHASE" and (person := supplier_buyer(row.supplier, table)):
        return Buyer(person, "supplier")
    if candidate := category_buyer(row.category, table, branch):
        return candidate
    if clean(row.code).casefold() == "dgd":
        return Buyer("Đồ gia dụng", "dgd")
    return Buyer("Chưa xác định", "unknown", ("BUYER_UNKNOWN",))
