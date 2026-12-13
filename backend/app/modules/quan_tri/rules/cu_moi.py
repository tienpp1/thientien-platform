"""Phân loại chung theo Kiot và mã hàng (C013)."""

import re

from .buyer import Prefix
from .models import Kind, KiotSpec, RuleConfig, RuleLine
from .normalize import clean, fold, words
from .year import UNKNOWN, extract


def classify_kind(
    row: RuleLine,
    kiot: KiotSpec,
    config: RuleConfig,
    year: int,
    code: Prefix | None,
    name: Prefix | None,
) -> tuple[Kind, str]:
    """§6.3. Ưu tiên khóa nguồn, sau đó mới xét quy tắc từng chi nhánh."""
    if kiot.mode == "FORCE_NEW":
        return "NEW", "R10"
    if kiot.mode == "FORCE_OLD":
        return "OLD", "6.3.2"
    sku = clean(row.code).upper()
    title = fold(row.name)
    category = fold(row.category)
    new_marker = bool(re.search(r"\(\s*hang moi 100\s*%\s*\)", title))
    if kiot.branch == "HN":
        if category in {fold(v) for v in config.hn_new_categories}:
            return "NEW", "6.3.3.1"
        if new_marker:
            return "NEW", "6.3.3.2"
        if sku.startswith("SP00") and name:
            return "OLD", "R11"
        return ("NEW" if title[:1].isdigit() else "OLD"), "6.3.3.4"
    if kiot.branch == "QN":
        if category == "new" or fold(row.brand) == "hang moi" or new_marker:
            return "NEW", "R13.0"
        if sku.startswith("SP00"):
            return "OLD", "R13"
        if sku in config.qn_unknown_codes:
            return "OLD", "R28"
        if re.match(r"[0-9]+\s*-", title):
            candidate = extract(row, kiot.branch, code, name, year)
            if candidate.label == UNKNOWN and not candidate.warnings:
                return "NEW", "R43"
        return "OLD", "6.3.4.5"
    if kiot.branch == "HCM":
        head = words(category.split(">>")[0])
        if "hang moi" in head:
            return "NEW", "6.3.5.category"
        if "hang cu" in head:
            return "OLD", "6.3.5.category"
        if config.hcm_brand_new and fold(row.brand) == "hang moi":
            return "NEW", "6.3.5.brand"
        return config.hcm_default, "6.3.5.default"
    raise ValueError("Thiếu quy tắc phân loại theo dòng cho chi nhánh.")
