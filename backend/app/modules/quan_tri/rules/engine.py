"""§6.1. Một cấu hình và ngày báo cáo cho cả lần phân loại, không I/O."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from .buyer import Prefix, prefix, resolve_buyer, transfer_prefix
from .cu_moi import classify_kind
from .models import Classification, GroupRule, Kind, KiotSpec, RuleConfig, RuleLine, Status
from .normalize import clean, seller_name, terms, words
from .prices import PriceIndex, product_key
from .product_group import GroupClassifier
from .year import resolve_year


@dataclass(frozen=True)
class SharedKind:
    kind: Kind
    rule: str


@dataclass(frozen=True)
class CatalogEntry:
    product: RuleLine
    result: Classification
    decision: SharedKind


type Catalog = dict[tuple[str, str], CatalogEntry]


class RuleEngine:
    def __init__(
        self,
        config: RuleConfig,
        kiots: Mapping[str, KiotSpec],
        report_date: date,
        learned: tuple[GroupRule, ...] = (),
    ) -> None:
        self.config = config.model_copy(deep=True)
        self.kiots = dict(kiots)
        self.year = report_date.year
        self.groups = GroupClassifier(self.config, learned)
        self.temporary = terms(config.temp_code_patterns)

    def _kiot(self, row: RuleLine) -> KiotSpec:
        if row.kiot not in self.kiots:
            raise ValueError("Kiot chưa được cấu hình.")
        return self.kiots[row.kiot]

    def _prefixes(self, row: RuleLine, kiot: KiotSpec) -> tuple[str, Prefix | None, Prefix | None]:
        branch = kiot.branch
        key = self.config.hcm_prefix_branch if branch == "HCM" else branch
        if kiot.mode == "FORCE_NEW":
            return key, None, None
        if key not in self.config.buyer_prefix:
            raise ValueError("Thiếu bảng tiền tố của chi nhánh.")
        table = self.config.buyer_prefix[key]
        return (
            key,
            prefix(row.code, table, branch, self.config),
            prefix(row.name, table, branch, self.config),
        )

    def _kind(self, row: RuleLine) -> SharedKind:
        kiot = self._kiot(row)
        _, code, name = self._prefixes(row, kiot)
        return SharedKind(*classify_kind(row, kiot, self.config, self.year, code, name))

    def classify_catalog(self, products: Sequence[RuleLine]) -> Catalog:
        """C013. Tính phân loại một lần cho từng sản phẩm và giữ ngữ cảnh gốc."""
        catalog: Catalog = {}
        for item in products:
            key = product_key(item.kiot, item.code)
            if not key[1]:
                raise ValueError("C013: Thiếu mã trong danh mục.")
            decision = self._kind(item)
            entry = CatalogEntry(item, self._classify(item, decision, None), decision)
            if key in catalog and catalog[key] != entry:
                raise ValueError("C013: Danh mục mâu thuẫn cho cùng mã hàng.")
            catalog[key] = entry
        return catalog

    def classify_batch(
        self,
        rows: Sequence[RuleLine],
        products: Sequence[RuleLine] = (),
        *,
        catalog: Catalog | None = None,
        prices: PriceIndex | None = None,
    ) -> list[Classification]:
        """C013. Dùng chung cũ/mới, luôn giữ NCC của từng dòng theo R32."""
        if catalog is not None and products:
            raise ValueError("Chỉ truyền một danh mục phân loại.")
        master = self.classify_catalog(products) if catalog is None else catalog
        kinds: dict[tuple[str, str], SharedKind] = {}
        results = []
        for row in rows:
            key = product_key(row.kiot, row.code)
            entry = master.get(key)
            if entry is not None:
                product, saved = entry.product, entry.result
                if saved.rule_version != self.config.version:
                    raise ValueError("C013: Sai phiên bản phân loại.")
                # Bổ sung dữ kiện thiếu ở dòng bán, giữ lại tín hiệu trái ngược.
                enriched = row.model_copy(
                    update={
                        "name": row.name or product.name,
                        "category": row.category or product.category,
                        "brand": row.brand or product.brand,
                        "is_active": row.is_active and product.is_active,
                        "discontinued": row.discontinued or product.discontinued,
                    }
                )
                same_inputs = (
                    enriched.name == product.name
                    and enriched.category == product.category
                    and enriched.brand == product.brand
                )
                if not same_inputs and self._kind(enriched).kind != saved.cu_moi:
                    raise ValueError("C013: Dòng nguồn mâu thuẫn với danh mục cũ/mới.")
                results.append(self._classify(enriched, entry.decision, prices, from_catalog=True))
            else:
                decision = self._kind(row)
                if key in kinds and kinds[key].kind != decision.kind:
                    raise ValueError("C013: Cần phân loại chung cho các dòng mâu thuẫn.")
                kinds[key] = decision
                results.append(self._classify(row, decision, prices))
        return results

    def classify(self, row: RuleLine, *, prices: PriceIndex | None = None) -> Classification:
        """§6.1. Phân loại một dòng độc lập, ví dụ một mã trong danh mục."""
        return self._classify(row, self._kind(row), prices)

    def _classify(
        self,
        row: RuleLine,
        shared: SharedKind,
        prices: PriceIndex | None,
        *,
        from_catalog: bool = False,
    ) -> Classification:
        kiot = self._kiot(row)
        config = self.config
        warnings: list[str] = []
        rules = ["6.1", shared.rule]
        if from_catalog:
            rules.append("C013")
        if kiot.branch == "HCM" and config.hcm_uncertain:
            warnings.append("HCM_RULE_UNCONFIRMED")
        if transfer_prefix(clean(row.code).upper(), config):
            warnings.append("BRANCH_TRANSFER_PREFIX")
            rules.append("R21")
        table, code, name = self._prefixes(row, kiot)
        buyer = None
        if shared.kind == "OLD":
            buyer = resolve_buyer(row, code, name, kiot.branch, config, table)
            warnings.extend(buyer.warnings)
        temporary = any(self.temporary.search(words(value)) for value in (row.name, row.code))
        if temporary:
            warnings.append("TEMP_CODE")
        price = prices.lookup(row.kiot, row.code) if prices else None
        year = resolve_year(
            row,
            shared.kind,
            kiot.branch,
            code,
            name,
            buyer,
            config,
            self.year,
            temporary,
            price.missing if price else False,
        )
        buyer_source = buyer.source if buyer else None
        if year.name_priority:
            buyer_source = "name"
        if buyer_source:
            rules.append(
                {
                    "code": "R31",
                    "name": "R22",
                    "supplier": "R30",
                    "category": "R40",
                    "dgd": "R46",
                    "unknown": "6.4.unknown",
                }[buyer_source]
            )
        rules.append(year.rule)
        warnings.extend(year.warnings)
        blocks = list(year.blocks)
        group = self.groups.classify(row, temporary)
        rules.extend((group.rule, "R82"))
        if group.conflict:
            blocks.append("C073")
            warnings.append("SEMANTIC_CONFLICT")
        if group.group == "PENDING":
            warnings.append("PRODUCT_GROUP_PENDING")
        if price:
            warnings.extend(price.warnings)
            rules.append("R28.price")
        if row.is_internal:
            warnings.append("INTERNAL_TRANSFER")
            rules.append("7")
        status: Status | None = None
        if row.source in ("02a", "02b"):
            status = "COMPLETED" if row.source == "02a" else "PENDING"
            rules.append("5.1." + row.source)
        return Classification(
            branch_code=kiot.branch,
            cu_moi=shared.kind,
            buyer_name=buyer.name if buyer else None,
            buyer_source=buyer_source,
            import_date=year.day,
            import_year_label=year.label,
            product_group=group.group,
            product_group_rule_id=group.learned_id,
            family_key=group.family,
            is_service=group.is_service,
            status=status,
            seller_name=seller_name(row.seller) if status else None,
            warnings=tuple(dict.fromkeys(warnings)),
            blocks=tuple(blocks),
            rule_version=config.version,
            rule_ids=tuple(dict.fromkeys(rules)),
        )
