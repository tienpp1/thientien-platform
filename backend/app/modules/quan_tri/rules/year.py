"""§6.5. Trả nhãn và ngày riêng, không biến năm ước tính thành ngày."""

import re
from dataclasses import dataclass, replace
from datetime import date

from .buyer import Buyer, Prefix
from .models import Kind, RuleConfig, RuleLine
from .normalize import clean, words

UNKNOWN = "Không xác định"


@dataclass(frozen=True)
class Year:
    label: str = UNKNOWN
    day: date | None = None
    warnings: tuple[str, ...] = ()
    blocks: tuple[str, ...] = ()
    rule: str = "6.5.unknown"


def parse_digits(digits: str, year: int, *, from_code: bool) -> Year:
    """R4-6, R9, R24-25. Giữ C019 ngay cả khi thay nhãn."""
    candidate = 2000 + int(digits[-2:])
    if candidate > year:
        return Year(warnings=("FUTURE_YEAR",), blocks=("C019",) if from_code else (), rule="R9")
    if candidate < 2018:
        return Year()
    if len(digits) == 6:
        try:
            day = date(candidate, int(digits[2:4]), int(digits[:2]))
        except ValueError:
            pass
        else:
            return Year(str(candidate), day, rule="R4")
    return Year(str(candidate), warnings=("YEAR_FROM_LAST2",), rule="R24")


def _from_code(row: RuleLine, branch: str, code: Prefix | None, year: int) -> Year:
    """R37, R39. Không suy từ model hay số đo."""
    if code:
        match = re.match(r"[0-9]{4,}", code.tail)
    elif branch in {"HN", "QN"}:
        match = re.match(r"[0-9]{6}(?![0-9])", clean(row.code))
    else:
        match = None
    if match:
        parsed = parse_digits(match[0], year, from_code=True)
        if parsed.label != UNKNOWN or parsed.warnings:
            return parsed
    # R37. Mã có dấu chuyển chi nhánh hoặc CP, không gán người từ phần này.
    embedded = re.match(r"(?:CP|[A-Z]{2,3}-[A-Z]{1,2})([0-9]{6})(?![0-9])", clean(row.code).upper())
    if embedded:
        return parse_digits(embedded[1], year, from_code=True)
    return Year()


def _from_name(row: RuleLine, name: Prefix | None, year: int) -> Year:
    if name and (match := re.match(r"[0-9]{4,}", name.tail)):
        return parse_digits(match[0], year, from_code=False)
    # CP300626, HN-H300623, 110924. Loại chuỗi SP00 và kích thước.
    match = re.search(
        r"(?:^|\s)(?:(?:HN-)?[A-Z]{1,2})?([0-9]{6})(?![0-9])", clean(row.name).upper()
    )
    if match and not match[0].strip().startswith("SP00"):
        return parse_digits(match[1], year, from_code=False)
    return Year()


def extract(
    row: RuleLine, branch: str, code: Prefix | None, name: Prefix | None, year: int
) -> Year:
    """§0.8, §6.5.1-5. Ưu tiên ngày rõ ràng trước khi suy năm từ hai số cuối."""
    primary = _from_code(row, branch, code, year)
    if primary.blocks:
        return primary
    secondary = _from_name(row, name, year)
    if primary.label == UNKNOWN:
        return secondary
    if secondary.day:
        if primary.day is None:
            return replace(secondary, warnings=("INVALID_CODE_DATE",))
        if primary.day.year != secondary.day.year:
            return replace(primary, warnings=("YEAR_CODE_NAME_MISMATCH",))
    return primary


def resolve_year(
    row: RuleLine,
    kind: Kind,
    branch: str,
    code: Prefix | None,
    name: Prefix | None,
    buyer: Buyer | None,
    config: RuleConfig,
    year: int,
    temporary: bool,
    missing: bool,
) -> Year:
    """R13, R17, R19-20, R28, R34-36, R44, ADR-017, C019."""
    sku = clean(row.code).upper()
    if kind == "NEW":
        result = Year("Hàng mới", rule="R34")
    elif branch == "QN" and sku.startswith("SP00"):
        result = Year(str(config.qn_sp_year), rule="R13")
    elif branch == "QN" and sku in config.qn_unknown_codes:
        result = Year(rule="R28")
    else:
        result = extract(row, branch, code, name, year)
        if temporary:
            label = str(year) if config.temp_code_year_mode == "current_year" else UNKNOWN
            result = Year(label, None, result.warnings, result.blocks, "R17")
        elif (
            branch == "DN"
            and buyer
            and "phu kien" not in words(row.name)
            and (
                (code and code.tail.startswith("-"))
                or (buyer.name in config.dn_new_buyers and "hang moi" in words(row.name))
            )
        ):
            result = Year(
                config.dn_new_in_old_label.format(year=year),
                result.day,
                result.warnings,
                result.blocks,
                "R36" if code and code.tail.startswith("-") else "R19",
            )
    if (
        row.source == "STOCK"
        and row.close_value != 0
        and (row.discontinued or not row.is_active or (missing and config.missing_is_discontinued))
    ):
        return Year("Không còn KD", result.day, result.warnings, result.blocks, "6.5.10")
    return result
