"""R28, R33. Tra chính xác theo Kiot và mã, không chọn tùy tiện khi khác giá."""

from collections.abc import Iterable
from dataclasses import dataclass

from pydantic import StrictInt

from .models import Record
from .normalize import clean


class Price(Record):
    kiot: str
    code: str
    base_price: StrictInt | None
    cost: StrictInt | None
    has_image: bool


@dataclass(frozen=True)
class PriceResult:
    base_price: int | None
    cost: int | None
    has_image: bool
    warnings: tuple[str, ...]
    missing: bool = False


def product_key(kiot: str, code: str) -> tuple[str, str]:
    return kiot, clean(code).upper()


class PriceIndex:
    def __init__(self, products: Iterable[Price]) -> None:
        self._entries: dict[tuple[str, str], list[Price]] = {}
        for price in products:
            if clean(price.code):
                self._entries.setdefault(product_key(price.kiot, price.code), []).append(price)

    def lookup(self, kiot: str, code: str) -> PriceResult:
        """§6.7. Giữ giá không mâu thuẫn và trả mọi cảnh báo liên quan."""
        entries = self._entries.get(product_key(kiot, code))
        if not entries:
            return PriceResult(None, None, False, ("PRICE_NOT_FOUND",), missing=True)
        prices = {p.base_price for p in entries}
        costs = {p.cost for p in entries}
        has_image = any(p.has_image for p in entries)
        warnings = []
        if len(prices) > 1 or len(costs) > 1:
            warnings.append("DUPLICATE_CODE_PRICE")
        if not all(prices):
            warnings.append("PRICE_NOT_FOUND")
        if not all(costs):
            warnings.append("COST_MISSING")
        if not has_image:
            warnings.append("NO_IMAGE")
        return PriceResult(
            entries[0].base_price if len(prices) == 1 else None,
            entries[0].cost if len(costs) == 1 else None,
            has_image,
            tuple(warnings),
        )
