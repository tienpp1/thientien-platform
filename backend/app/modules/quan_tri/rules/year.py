"""§6.5. Trả nhãn và ngày riêng, không biến năm ước tính thành ngày."""

import re
from dataclasses import dataclass, replace
from datetime import date

from .buyer import Buyer, Prefix
from .models import Kind, RuleConfig, RuleLine
from .normalize import clean, parse_ddmmyy, words

UNKNOWN = "Không xác định"


@dataclass(frozen=True)
class Year:
    label: str = UNKNOWN
    day: date | None = None
    warnings: tuple[str, ...] = ()
    blocks: tuple[str, ...] = ()
    rule: str = "6.5.unknown"
    name_priority: bool = False


def parse_digits(digits: str, year: int, *, from_code: bool) -> Year:
    """R4-6, R9, R24-25. Giữ C019 ngay cả khi thay nhãn."""
    candidate = 2000 + int(digits[-2:])
    if candidate > year:
        return Year(warnings=("FUTURE_YEAR",), blocks=("C019",) if from_code else (), rule="R9")
    if candidate < 2018:
        return Year()
    if day := parse_ddmmyy(digits):
        return Year(str(candidate), day, rule="R4")
    return Year(str(candidate), warnings=("YEAR_FROM_LAST2",), rule="R24")


def _from_code(row: RuleLine, branch: str, code: Prefix | None, year: int) -> Year:
    """R37, R39. Không suy từ model hay số đo."""
    digits = code.digits if code else ""
    if not code and branch in {"HN", "QN"}:
        match = re.match(r"[0-9]{6}(?![0-9])", clean(row.code))
        digits = match[0] if match else ""
    if digits:
        parsed = parse_digits(digits, year, from_code=True)
        if parsed.label != UNKNOWN or parsed.warnings:
            return parsed
    # R37. Mã có dấu chuyển chi nhánh hoặc CP, không gán người từ phần này.
    embedded = re.match(r"(?:CP|[A-Z]{2,3}-[A-Z]{1,2})([0-9]{6})(?![0-9])", clean(row.code).upper())
    if embedded:
        return parse_digits(embedded[1], year, from_code=True)
    return Year()


def _from_name(row: RuleLine, name: Prefix | None, year: int) -> Year:
    if name and (digits := name.digits):
        return parse_digits(digits, year, from_code=False)
    # CP300626, HN-H300623, 110924. Loại chuỗi SP00 và kích thước.
    match = re.search(
        r"(?:^|\s)(?:(?:HN-)?[A-Z]{1,2})?([0-9]{6})(?![0-9])", clean(row.name).upper()
    )
    if match and not match[0].strip().startswith("SP00"):
        return parse_digits(match[1], year, from_code=False)
    return Year()


def extract(
    row: RuleLine,
    branch: str,
    code: Prefix | None,
    name: Prefix | None,
    year: int,
    *,
    prefer_name_on_day_conflict: bool = False,
) -> Year:
    """R22, §6.5. Chỉ mã thu mua rõ ràng ở đầu tên được ưu tiên khi lệch người hoặc năm."""
    primary = _from_code(row, branch, code, year)
    if primary.blocks:
        return primary  # C019 luôn có hiệu lực, kể cả khi tên cho ra ngày hợp lệ.
    secondary = _from_name(row, name, year)
    if primary.label == UNKNOWN:
        return secondary

    structured = name is not None and name.clear_year is not None
    if structured and "FUTURE_YEAR" in secondary.warnings:
        return replace(secondary, name_priority=True)
    if secondary.day and primary.day is None:
        if not code or code.clear_year is None:
            return replace(secondary, warnings=("INVALID_CODE_DATE",))
        if primary.label == secondary.label:
            return secondary

    if secondary.day or structured:
        different_year = primary.label != secondary.label
        different_buyer = code is not None and name is not None and code.buyer != name.buyer
        if different_year or different_buyer:
            selected = secondary if structured else primary
            warnings = selected.warnings
            if different_year:
                warnings += ("YEAR_CODE_NAME_MISMATCH",)
            return replace(selected, warnings=warnings, name_priority=structured)
        if primary.day and secondary.day and primary.day != secondary.day:
            # TODO(verify): §25.11. Chỉ lệch ngày không kích hoạt R22.
            use_name = code is not None and structured and prefer_name_on_day_conflict
            selected = secondary if use_name else primary
            return replace(selected, warnings=("DATE_CODE_NAME_MISMATCH",))
    elif name and len(name.digits) == 6:
        return replace(primary, warnings=(*primary.warnings, "INVALID_NAME_DATE"))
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
        result = extract(
            row,
            branch,
            code,
            name,
            year,
            prefer_name_on_day_conflict=config.same_buyer_year_date_source == "name",
        )
        if temporary:
            label = str(year) if config.temp_code_year_mode == "current_year" else UNKNOWN
            result = replace(result, label=label, day=None, rule="R17")
        elif (
            branch == "DN"
            and buyer
            and "phu kien" not in words(row.name)
            and (
                (code and code.tail.startswith("-"))
                or (buyer.name in config.dn_new_buyers and "hang moi" in words(row.name))
            )
        ):
            result = replace(
                result,
                label=config.dn_new_in_old_label.format(year=year),
                rule="R36" if code and code.tail.startswith("-") else "R19",
            )
    if (
        row.source == "STOCK"
        and row.close_value != 0
        and (row.discontinued or not row.is_active or (missing and config.missing_is_discontinued))
    ):
        return replace(result, label="Không còn KD", rule="6.5.10")
    return result
