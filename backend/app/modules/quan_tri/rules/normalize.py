"""§6.1. Không làm mất dấu khi so khớp chính xác mã hàng."""

import re
import unicodedata
from collections.abc import Iterable
from datetime import date


def clean(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def parse_ddmmyy(digits: str) -> date | None:
    """§6.5.1. Kiểm tra lịch trước khi xét mức ưu tiên của ngày."""
    if not re.fullmatch(r"[0-9]{6}", digits):
        return None
    try:
        return date(2000 + int(digits[4:]), int(digits[2:4]), int(digits[:2]))
    except ValueError:
        return None


def fold(text: str) -> str:
    """§6.1. So từ khóa tiếng Việt không dấu."""
    decomposed = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return clean("".join(c for c in decomposed if unicodedata.category(c) != "Mn"))


def words(text: str) -> str:
    return clean(re.sub(r"[^a-z0-9]+", " ", fold(text)))


def terms(phrases: Iterable[str]) -> re.Pattern[str]:
    """R81. Khớp trọn từ, không diễn giải cấu hình như biểu thức chính quy."""
    alternatives = "|".join(re.escape(words(p)) for p in phrases if words(p))
    return re.compile(rf"\b(?:{alternatives})\b" if alternatives else r"(?!)")


def seller_name(raw: str) -> str:
    """§1.3, §19, R71. Không để số điện thoại tạo nhóm nhân viên riêng."""
    text = re.sub(r"(?<!\d)(?:\+?84|0)(?:[ .()-]*[0-9]){9,10}(?!\d)", "", raw)
    return clean(text).strip(" -|/()")
