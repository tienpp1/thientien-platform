"""§5.2 → §6. Dùng chung danh mục theo Kiot, giữ tham chiếu từng dòng nguồn."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from hashlib import sha256
from typing import Any

from pydantic import TypeAdapter

from ..rules.engine import Catalog, RuleEngine
from ..rules.models import Classification, RuleLine
from ..rules.prices import Price, PriceIndex, product_key
from ..rules.reconciliation import Fact, facts
from ..sources.base import SourceBundle, SrcProduct, SrcPurchase, SrcSale, SrcStock

type PartnerMap = dict[tuple[str, str, str], str]
type Row = tuple[Any, ...]
type Rows = dict[tuple[str, str], Row]
type Movement = SrcPurchase | SrcSale | SrcStock
type Decisions = dict[RuleLine, Classification]

PRODUCTS = TypeAdapter(list[SrcProduct])
BUNDLES = TypeAdapter(list[SourceBundle])


@dataclass
class CatalogCache:
    """Chỉ dùng lại phân loại trong cùng lô khi quy tắc, giá và sản phẩm giữ nguyên."""

    signature: bytes = b""
    catalog: Catalog = field(default_factory=dict)
    decisions: Decisions = field(default_factory=dict)
    prices: PriceIndex = field(default_factory=lambda: PriceIndex([]))

    def prepare(
        self,
        engine: RuleEngine,
        bundles: list[SourceBundle],
        rules: bytes,
        stopped: set[tuple[str, str]],
    ) -> None:
        digest = sha256(rules)
        for b in bundles:
            digest.update(b.kiot_code.encode())
            digest.update(
                PRODUCTS.dump_json(b.products, exclude={"__all__": {"on_hand", "created_at"}})
            )
        if digest.digest() == self.signature:
            return
        lines, prices = [], []
        for b in bundles:
            for p in b.products:
                lines.append(
                    RuleLine(
                        kiot=b.kiot_code,
                        code=p.code,
                        name=p.name,
                        category=p.category_path,
                        brand=p.brand,
                        source="PRODUCT",
                        is_active=p.is_active,
                        discontinued=product_key(b.kiot_code, p.code) in stopped,
                    )
                )
                prices.append(
                    Price(
                        kiot=b.kiot_code,
                        code=p.code,
                        base_price=p.base_price,
                        cost=p.cost,
                        has_image=bool(p.images),
                    )
                )
        self.catalog = engine.classify_catalog(lines)
        self.prices = PriceIndex(prices)
        self.decisions.clear()
        self.signature = digest.digest()


@dataclass
class Projection:
    purchase: Rows = field(default_factory=dict)
    sale: Rows = field(default_factory=dict)
    stock: Rows = field(default_factory=dict)
    source: list[Fact] = field(default_factory=list)


def rule_line(
    kiot: str, item: Movement, partners: PartnerMap, stopped: set[tuple[str, str]]
) -> tuple[RuleLine, str | None]:
    base = RuleLine(
        kiot=kiot,
        code=item.product_code,
        name=item.product_name,
        category=item.category_path,
        discontinued=product_key(kiot, item.product_code) in stopped,
    )
    if isinstance(item, SrcStock):
        return base.model_copy(update={"brand": item.brand, "close_value": item.close_value}), None
    if isinstance(item, SrcPurchase):
        branch = partners.get((kiot, "SUPPLIER", item.supplier_code))
        return base.model_copy(
            update={
                "source": "PURCHASE",
                "supplier": item.supplier_name,
                "doc_code": item.doc_code,
                "brand": item.brand,
                "gross_value": item.gross_value,
                "return_value": item.return_value,
                "net_value": item.net_value,
                "is_internal": branch is not None,
            }
        ), branch
    branch = partners.get((kiot, "CUSTOMER", item.customer_code))
    return base.model_copy(
        update={
            "source": "02a" if item.status == "COMPLETED" else "02b",
            "doc_code": item.doc_code,
            "amount": item.amount,
            "seller": item.seller_raw,
            "is_internal": branch is not None,
        }
    ), branch


def movements(b: SourceBundle) -> Iterable[tuple[Movement, str]]:
    for key, items in (
        ("purchase_lines", b.purchase_lines),
        ("sale_lines", b.sale_lines),
        ("stock_lines", b.stock_lines),
    ):
        yield from zip(items, b.source_refs[key], strict=True)


def project(
    engine: RuleEngine,
    bundles: list[SourceBundle],
    cache: CatalogCache,
    partners: PartnerMap,
    stopped: set[tuple[str, str]],
) -> Projection:
    output = Projection()
    for b in bundles:
        k = b.kiot_code
        entries = [
            (item, ref, *rule_line(k, item, partners, stopped)) for item, ref in movements(b)
        ]
        lines = [line for _, _, line, _ in entries]
        fresh = []
        for line in lines:
            if line in cache.decisions:
                continue
            if line.code.strip():
                fresh.append(line)
            else:
                # R28, R33. Hai dòng bán trống mã có thể là hai sản phẩm khác nhau.
                cache.decisions[line] = engine.classify(line, prices=cache.prices)
        classified = engine.classify_batch(fresh, catalog=cache.catalog, prices=cache.prices)
        cache.decisions.update(zip(fresh, classified, strict=True))
        results = [cache.decisions[line] for line in lines]
        output.source.extend(facts(lines, results))
        for (item, ref, line, other), r in zip(entries, results, strict=True):
            price = cache.prices.lookup(k, line.code)
            common = (
                r.branch_code,
                line.code,
                line.name,
                r.cu_moi,
                r.buyer_name,
                r.buyer_source,
                r.import_date,
                r.import_year_label,
                r.product_group,
                r.family_key,
                r.product_group_rule_id,
                r.is_service,
                r.rule_version,
                list(r.rule_ids),
                list(r.warnings),
                list(r.blocks),
            )
            if isinstance(item, SrcPurchase):
                expected = price.base_price * item.qty if price.base_price else None
                output.purchase[k, ref] = (
                    *common,
                    item.doc_code,
                    item.doc_date,
                    item.supplier_code,
                    item.supplier_name,
                    item.qty,
                    item.net_value,
                    expected,
                    line.is_internal,
                    other,
                )
            elif isinstance(item, SrcSale):
                cost = price.cost * item.qty if price.cost else None
                output.sale[k, ref] = (
                    *common,
                    r.status,
                    item.doc_code,
                    item.doc_date,
                    r.seller_name,
                    item.qty,
                    item.amount,
                    cost,
                    line.is_internal,
                    other,
                )
            elif item.close_value:
                output.stock[k, ref] = (
                    *common,
                    item.close_qty,
                    item.close_value,
                    item.in_qty,
                    item.out_qty,
                    price.base_price,
                    price.cost,
                    price.has_image,
                )
    return output
