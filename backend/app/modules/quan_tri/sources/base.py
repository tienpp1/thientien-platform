"""§5.2. Một Kiot và một Ngày dữ liệu, độc lập với cơ sở dữ liệu và mạng."""

from datetime import date
from typing import Literal, Protocol

from pydantic import AwareDatetime, StrictInt

from ..rules.models import Record, Status


class SrcProduct(Record):
    code: str
    name: str
    category_path: str
    brand: str
    base_price: StrictInt | None
    cost: StrictInt | None
    on_hand: StrictInt
    images: list[str]
    is_active: bool
    created_at: AwareDatetime | None


class SrcItem(Record):
    product_code: str
    product_name: str
    category_path: str


class SrcPurchase(SrcItem):
    doc_code: str
    doc_date: date
    supplier_code: str
    supplier_name: str
    brand: str
    qty: StrictInt
    gross_value: StrictInt
    return_value: StrictInt
    net_value: StrictInt


class SrcSale(SrcItem):
    status: Status
    doc_code: str
    doc_date: date
    seller_raw: str
    customer_code: str
    customer_name: str
    qty: StrictInt
    list_value: StrictInt
    amount: StrictInt


class SrcStock(SrcItem):
    brand: str
    open_qty: StrictInt
    open_value: StrictInt
    in_qty: StrictInt
    in_value: StrictInt
    out_qty: StrictInt
    out_value: StrictInt
    close_qty: StrictInt
    close_value: StrictInt


class SourceBundle(Record):
    kiot_code: str
    data_date: date
    source_type: Literal["demo", "excel", "kiotviet"]
    products: list[SrcProduct]
    purchase_lines: list[SrcPurchase]
    sale_lines: list[SrcSale]
    stock_lines: list[SrcStock]
    # Một tham chiếu gốc cho mỗi dòng theo thứ tự của từng phân hệ.
    source_refs: dict[str, list[str]]
    returns_complete: bool = True
    stale: bool = False
    capture_stock: bool = True


class Source(Protocol):
    def load(self, kiot_code: str, data_date: date) -> SourceBundle: ...
