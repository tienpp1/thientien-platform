"""§6, §15. Cấu hình đã seed và phân loại dùng chung theo phiên bản."""

from datetime import date

import pytest
from conftest import Platform
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.modules.quan_tri.classification.defaults import load_defaults
from app.modules.quan_tri.classification.models import (
    ProductClassification,
    ProductGroupRule,
    RuleConfigVersion,
)
from app.modules.quan_tri.classification.repository import load_engine, save_catalog
from app.modules.quan_tri.rules.models import RuleLine
from app.platform.models import User

pytestmark = pytest.mark.integration
DAY = date(2026, 12, 10)


def test_catalog_roundtrip_and_replay(platform_db: Platform) -> None:
    db = platform_db.db
    engine = load_engine(db, DAY)
    assert engine.config == load_defaults()
    product = RuleLine(
        kiot="HN", code="N-dnKSV02", name="Kệ", category="19-Kệ sắt V", source="PRODUCT"
    )
    for _ in range(2):
        save_catalog(db, engine, [product])
    assert db.scalar(select(func.count()).select_from(ProductClassification)) == 1
    saved = db.get(ProductClassification, ("HN", "N-DNKSV02", engine.config.version))
    assert saved and saved.cu_moi == "NEW"
    assert saved.rule_ids == list(engine.classify(product).rule_ids)
    assert saved.product_group == "G1"
    assert saved.buyer_name is None


def test_versions_and_learned_rule(platform_db: Platform) -> None:
    db = platform_db.db
    actor = db.scalars(select(User).where(User.username == "admin.demo")).one()
    old = db.scalars(select(RuleConfigVersion).where(RuleConfigVersion.is_active)).one()
    config = old.config | {"version": 2, "temp_code_year_mode": "unknown"}
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(RuleConfigVersion(version=2, config=config, is_active=True, note="Test"))
        db.flush()
    old.is_active = False
    db.flush()
    db.add(RuleConfigVersion(version=2, config=config, is_active=True, note="Test"))
    rule = ProductGroupRule(
        scope="family",
        pattern="Bộ thử",
        group_code="G3",
        created_by=actor.id,
        active=True,
        priority=10,
    )
    db.add(rule)
    db.flush()
    engine = load_engine(db, DAY)
    assert engine.config.version == 2
    assert engine.config.temp_code_year_mode == "unknown"
    result = engine.classify(RuleLine(kiot="DN_CU", code="H190625", name="Bộ thử 20cm"))
    assert result.product_group_rule_id == rule.id
    assert result.product_group == "G3"
    assert old.config["temp_code_year_mode"] == "current_year"


def test_common_catalog_and_line_specific_buyer(platform_db: Platform) -> None:
    db = platform_db.db
    engine = load_engine(db, DAY)
    product = RuleLine(kiot="HN", code="X", name="Ghế", source="PRODUCT")
    catalog = save_catalog(db, engine, [product])
    rows = [
        RuleLine(kiot="HN", code="X", source="PURCHASE", supplier=supplier)
        for supplier in ("Hải", "Thiệp")
    ]
    results = engine.classify_batch(rows, catalog=catalog)
    assert [item.buyer_name for item in results] == ["Hải", "Thiệp"]
    assert all(item.cu_moi == "OLD" for item in results)
    assert all(item.product_group == "G1" for item in results)
