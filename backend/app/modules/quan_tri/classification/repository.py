"""§6.3.6, §15. Đọc cấu hình và ghi danh mục trong giao dịch do bên gọi quản lý."""

from collections.abc import Sequence
from datetime import date
from itertools import batched

from sqlalchemy import bindparam, func, literal_column, select
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import Session

from app.modules.quan_tri.rules.engine import Catalog, RuleEngine
from app.modules.quan_tri.rules.models import (
    GroupRule,
    KiotSpec,
    RuleConfig,
    RuleLine,
)
from app.platform.models import Kiot

from .models import ProductClassification, ProductGroupRule, RuleConfigVersion


def load_engine(db: Session, report_date: date) -> RuleEngine:
    """§6.1. Đóng băng bộ quy tắc cho một lần chạy."""
    active = db.scalars(select(RuleConfigVersion).where(RuleConfigVersion.is_active)).one()
    config = RuleConfig.model_validate(active.config)
    if config.version != active.version:
        raise ValueError("Phiên bản cấu hình quy tắc không khớp.")
    kiots = {
        k.code: KiotSpec.model_validate({"branch": k.branch_code, "mode": k.cu_moi_mode})
        for k in db.scalars(select(Kiot).where(Kiot.is_active))
    }
    learned = tuple(
        GroupRule.model_validate(item, from_attributes=True)
        for item in db.scalars(select(ProductGroupRule).where(ProductGroupRule.active))
    )
    return RuleEngine(config, kiots, report_date, learned)


def save_catalog(db: Session, engine: RuleEngine, products: Sequence[RuleLine]) -> Catalog:
    """C013. Một kết quả trên mỗi khóa, không ghi đè phiên bản cũ."""
    if any(item.source != "PRODUCT" for item in products):
        raise ValueError("C013: Danh mục chỉ nhận dòng sản phẩm.")
    catalog = engine.classify_catalog(products)
    persist_catalog(db, catalog)
    return catalog


def persist_catalog(db: Session, catalog: Catalog) -> None:
    """Ghi lại đúng kết quả M2 đã dùng cho V1 khi cổng kiểm tra cho phép."""
    # M5 duyệt quy tắc trên cả danh mục. Một tham số JSONB mỗi lô để tránh
    # biên dịch hàng nghìn biểu thức SQL cho từng lần phát hành.
    table = ProductClassification.__table__
    columns = [c.name for c in table.c if c.server_default is None]
    batch_rows = func.jsonb_populate_recordset(
        literal_column("NULL::product_classification"), bindparam("items", type_=JSONB)
    ).table_valued(*columns)
    stmt = insert(ProductClassification).from_select(columns, select(batch_rows))
    changes = {c: stmt.excluded[c] for c in columns if not table.c[c].primary_key}
    upsert = stmt.on_conflict_do_update(
        index_elements=["kiot_code", "product_code", "rule_version"],
        set_=changes | {"updated_at": func.now(), "classified_at": func.now()},
    )
    for batch in batched(catalog.items(), 1000):
        rows = [
            {
                "kiot_code": kiot,
                "product_code": code,
                **entry.result.model_dump(
                    mode="json",
                    exclude={
                        "branch_code",
                        "seller_name",
                        "status",
                        "blocks",
                        "is_service",
                        "family_key",
                    },
                ),
            }
            for (kiot, code), entry in batch
        ]
        db.connection().execute(upsert, {"items": rows})
