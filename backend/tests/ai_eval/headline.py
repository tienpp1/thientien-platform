"""Independent checks of the conclusion, rather than mere presence of a fact."""

import re
from decimal import Decimal

from app.modules.quan_tri.ai.contracts import Answer, Evidence

# Language variants are acceptable. The amount must describe this measure.
LABELS = {
    "sales": r"(?<!chưa )hoàn thành|doanh thu thực",
    "pending": r"đơn (?:chưa hoàn thành|chờ)",
    "forecast": r"dự kiến|nếu hoàn thành",
    "purchases": r"thu mua(?: thuần)?|nhập nội bộ",
    "resale": r"tiền bán dự kiến",
    "inventory": r"(?:giá trị )?tồn",
}


def value(e: Evidence, key: str) -> int:
    found = [f.value for f in e.data if f.key == key]
    assert len(found) == 1 and found[0] is not None, (key, found)
    return int(found[0])


def audit_primary(answer: Answer, key: str, *, rank: bool = False) -> None:
    """Call after checking evidence against V1 for each side of the request."""
    first = answer.evidence[0]
    message = answer.message.lower()
    label = LABELS[key]
    amount = value(first, key)
    for section in answer.evidence:
        if section.tool == first.tool:
            field = next(f for f in section.data if f.key == key)
            assert re.search(rf"\b(?:{label})\b", field.label.lower()), (key, field.label)
    if rank:
        assert first.rows and first.data[0].key == key
        values = []
        for row in first.rows:
            field = row.data[0]
            assert field.key == key and field.value is not None
            assert re.search(label, field.label.lower())
            values.append(int(field.value))
            share = next(f for f in row.data if f.key == "share")
            assert share.value == (str(Decimal(field.value) / amount) if amount else None)
        assert values == sorted(values, reverse=True)
        assert first.rows[0].label.lower() in message
        amount = values[0]
    elif len(answer.evidence) == 2 and first.tool == answer.evidence[1].tool:
        second = answer.evidence[1]
        amount -= value(second, key)
        assert value(first, "delta") == amount
        for part in (first, second):
            assert part.period in answer.message and part.scope_applied in answer.message
    # Compare the signed main amount even if the card also carries two other
    # correct amounts. Do not match 'hoàn thành' inside 'chưa hoàn thành'.
    main = re.search(r"(?<![\d.])([+-]?\d+(?:\.\d{3})*)\s*(?:đ|vnd)\b", message)
    assert main and int(main[1].replace(".", "")) == amount, (key, amount, message)
    assert re.search(rf"\b(?:{label})\b", message[: main.start()]), (key, message)
