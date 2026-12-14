"""§14. Các sai lệch được tạo trực tiếp trong PostgreSQL, trước khi phát hành."""

from datetime import date

import pytest
from conftest import Platform
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.demo.generator import initialize
from app.modules.quan_tri.pipeline.build_v1 import CatalogCache
from app.modules.quan_tri.pipeline.publish import publish
from app.modules.quan_tri.pipeline.run import process, stage
from app.modules.quan_tri.sources.demo import SIZES, DemoSource

pytestmark = pytest.mark.integration
DAY = date(2026, 10, 1)


def samples() -> DemoSource:
    return DemoSource(2026, {kiot: 80 for kiot in SIZES})


def test_publish_and_block(platform_db: Platform) -> None:
    db = platform_db.db
    bundles = samples().day(DAY)
    first = process(db, DAY, bundles)
    assert first.status == "PUBLISHED"
    assert process(db, DAY, bundles).id == first.id
    assert db.scalar(text("SELECT count(*) FROM report_run")) == 1
    snapshot = db.scalar(text("SELECT payload FROM report_snapshot"))
    assert snapshot
    draft = stage(db, DAY, bundles)
    db.execute(
        text("""
        UPDATE v1_sale SET amount=amount+1 WHERE ctid=(
          SELECT ctid FROM v1_sale WHERE run_id=:id AND NOT is_internal LIMIT 1)
    """),
        {"id": draft.id},
    )
    result = publish(db, draft)
    assert result.status == "BLOCKED"
    assert {"C001", "C010", "C012", "C015", "C016", "C022"} <= result.failed
    assert db.scalar(text("SELECT id FROM report_run WHERE status='PUBLISHED'")) == first.id
    assert db.scalars(text("SELECT payload FROM report_snapshot")).all() == [snapshot]
    assert db.scalar(text("SELECT count(*) FROM classification_queue")) > 0


def test_e020_compensated_errors(platform_db: Platform) -> None:
    db = platform_db.db
    draft = stage(db, DAY, samples().day(DAY))
    db.execute(
        text("""
        UPDATE v1_purchase SET net_value=net_value+
        CASE WHEN product_code IN ('H010125','HL010126') THEN 1 ELSE -1 END
        WHERE ctid IN (SELECT DISTINCT ON (product_code) ctid FROM v1_purchase
          WHERE kiot_code='DN_CU' AND product_code IN
          ('H010125','H010126','HL010125','HL010126') ORDER BY product_code,source_ref)
    """)
    )
    result = publish(db, draft)
    assert result.status == "BLOCKED"
    assert {"C003", "C004", "C016", "C022"} <= result.failed
    assert {"C001", "C002"}.isdisjoint(result.failed)


def test_rule_book_pipeline(platform_db: Platform) -> None:
    db = platform_db.db
    run = process(db, DAY, samples().day(DAY))
    assert run.status == "PUBLISHED"
    for table in ("v1_purchase", "v1_stock", "v1_sale"):
        rows = db.execute(
            text(f"""
            SELECT product_code,buyer_name,import_date,warnings,rule_version,rule_ids
            FROM {table} WHERE kiot_code='DN_CU'
        """)
        ).all()
        by_code = {r.product_code: r for r in rows}
        assert all(r.rule_ids and r.rule_version == 1 for r in rows)
        for code, day, warning in [
            ("H190625", date(2026, 6, 20), "YEAR_CODE_NAME_MISMATCH"),
            ("H310224", date(2025, 6, 19), "INVALID_CODE_DATE"),
        ]:
            line = by_code[code]
            assert (line.buyer_name, line.import_date) == ("Hoàng", day)
            assert warning in line.warnings
    for warning in ("COST_MISSING", "PRICE_NOT_FOUND"):
        assert db.scalar(
            text("""
            SELECT count(*) FROM v1_sale WHERE :warning = ANY(warnings)
            AND cost_value IS NULL
        """),
            {"warning": warning},
        )
    assert not db.scalar(text("SELECT count(*) FROM v1_sale WHERE seller_name LIKE '%0900%'"))
    assert {"Không xác định", "Không còn KD", "2026 - Hàng mới"} <= set(
        db.scalars(text("SELECT import_year_label FROM v1_stock"))
    )
    assert {"Chưa xác định", "Đồ gia dụng"} <= set(
        db.scalars(text("SELECT buyer_name FROM v1_purchase"))
    )
    assert db.scalar(text("SELECT status FROM check_result WHERE code='W001'")) == "WARN"
    assert db.scalar(text("SELECT payload FROM report_snapshot"))["group_stock_available"] is False


def test_source_gate(platform_db: Platform) -> None:
    db = platform_db.db
    bundles = samples().day(DAY)
    assert "W003" in process(db, DAY, bundles[1:]).failed
    assert "W003" in process(db, DAY, [*bundles, bundles[0]]).failed
    assert not db.scalar(text("SELECT count(*) FROM report_snapshot"))
    bad = bundles[0].purchase_lines[0]
    bundles[0].purchase_lines[0] = bad.model_copy(update={"net_value": bad.net_value + 1})
    assert "C001" in process(db, DAY, bundles).failed


def test_replay_reads_database_and_keeps_snapshot(platform_db: Platform) -> None:
    db = platform_db.db
    bundles = samples().day(DAY)
    first = process(db, DAY, bundles)
    snapshot = db.scalar(text("SELECT payload FROM report_snapshot"))
    db.execute(
        text("""
        UPDATE v1_stock SET close_value=close_value-1
        WHERE kiot_code='DN_CU' AND product_code='dgd'
    """)
    )
    replay = process(db, DAY, bundles)
    assert replay.status == "BLOCKED"
    assert {"C001", "C007", "C008", "C009", "C022"} <= replay.failed
    assert db.scalar(text("SELECT run_id FROM report_snapshot")) == first.id
    assert db.scalar(text("SELECT payload FROM report_snapshot")) == snapshot


def test_approved_transfers_only(platform_db: Platform) -> None:
    db = platform_db.db
    initialize(db, platform_db.config)
    source = samples()
    for n, status in ((4, "PENDING"), (5, "COMPLETED")):
        day = DAY.replace(day=n)
        bundles = source.day(day)
        run = process(db, day, bundles)
        assert run.status == "PUBLISHED"
        row = db.execute(
            text("""
            SELECT status,amount,counterpart_branch,warnings,product_code
            FROM v1_sale WHERE run_id=:id AND is_internal"""),
            {"id": run.id},
        ).one()
        assert row.status == status and row.counterpart_branch == "QN"
        assert "INTERNAL_TRANSFER" in row.warnings
        payload = db.scalar(
            text("SELECT payload FROM report_snapshot WHERE run_id=:id"), {"id": run.id}
        )
        gross = sum(s.amount for b in bundles for s in b.sale_lines)
        assert sum(v[-1] for v in payload["sale"]) == gross - row.amount
        received = db.execute(
            text("""
            SELECT product_code,counterpart_branch,net_value FROM v1_purchase
            WHERE run_id=:id AND is_internal"""),
            {"id": run.id},
        ).one_or_none()
        if n == 4:
            assert received is None
        else:
            assert received and received.counterpart_branch == "DN"
            assert received.product_code == row.product_code
            internal = received.net_value
            incoming = sum(p.net_value for b in bundles for p in b.purchase_lines)
            assert sum(v[-1] for v in payload["purchase"]) == incoming - internal
    db.execute(text("UPDATE setting SET value='true' WHERE key='internal_purchase_in_thu_mua'"))
    changed = process(db, day, bundles)
    assert changed.id != run.id
    assert (
        db.scalar(text("SELECT status FROM report_run WHERE id=:id"), {"id": run.id})
        == "SUPERSEDED"
    )
    updated = db.scalar(
        text("SELECT payload FROM report_snapshot WHERE run_id=:id"), {"id": changed.id}
    )
    assert sum(v[-1] for v in updated["purchase"]) == incoming
    db.execute(text("UPDATE internal_partner SET confirmed_at=NULL"))
    unconfirmed = process(db, day, bundles)
    assert unconfirmed.status == "PUBLISHED"
    assert not db.scalar(
        text("SELECT count(*) FROM v1_sale WHERE is_internal AND run_id=:id"),
        {"id": unconfirmed.id},
    )


def test_global_and_scoped_failures(platform_db: Platform) -> None:
    db = platform_db.db
    bundles = samples().day(DAY)
    item = bundles[0].products[0]
    bundles[0].products[0] = item.model_copy(update={"code": "H190627"})
    bad = process(db, DAY, bundles)
    assert bad.status == "BLOCKED" and {"C019", "C022"} <= bad.failed
    assert db.scalar(text("SELECT count(*) FROM product_classification")) == 0
    bundles[0].products[0] = item
    db.execute(
        text("""INSERT INTO product_group_rule
        (scope,pattern,group_code,priority,active,created_by)
        SELECT 'code','H190625','G2',50,true,id FROM app_user WHERE username='admin.demo'""")
    )
    bundles[0] = bundles[0].model_copy(update={"returns_complete": False, "stale": True})
    scoped = process(db, DAY, bundles)
    assert scoped.status == "PUBLISHED"
    states = {
        c: s
        for c, s in db.execute(
            text("SELECT code,status FROM check_result WHERE run_id=:id"), {"id": scoped.id}
        )
    }
    assert states["C073"] == "FAIL" and states["C022"] == "PASS"
    assert all(states[c] == "WARN" for c in ("W001", "W002", "W003"))
    assert not db.scalar(text("SELECT payload FROM report_snapshot"))["group_stock_available"]


def test_cross_table_and_price_exceptions(platform_db: Platform) -> None:
    db = platform_db.db
    bundles = samples().day(DAY)
    p = bundles[0].products[0]
    bundles[0].products.append(p.model_copy(update={"base_price": 123}))
    bundles[0].source_refs["products"].append("other-row")
    draft = stage(db, DAY, bundles)
    assert db.scalar(
        text("""
        SELECT count(*) FROM v1_purchase WHERE product_code='H190625'
        AND 'DUPLICATE_CODE_PRICE'=ANY(warnings) AND expected_sale_value IS NULL""")
    )
    db.execute(text("UPDATE v1_sale SET cu_moi='NEW' WHERE product_code='H190625'"))
    db.execute(text("UPDATE v1_stock SET buyer_name='Sai' WHERE product_code='H190625'"))
    result = publish(db, draft)
    assert result.status == "BLOCKED"
    assert {"C013", "C014", "C022"} <= result.failed
    assert not db.scalar(text("SELECT count(*) FROM snap_stock_daily"))


def test_snapshot_immutable(platform_db: Platform) -> None:
    db = platform_db.db
    run = process(db, DAY, samples().day(DAY))
    assert run.status == "PUBLISHED"
    with pytest.raises(DBAPIError), db.begin_nested():
        db.execute(text("UPDATE report_snapshot SET payload='{}'"))


def test_source_change_and_missing_reference(platform_db: Platform) -> None:
    db = platform_db.db
    bundles = samples().day(DAY)
    draft = stage(db, DAY, bundles)
    db.execute(
        text("""
        UPDATE src_purchase_line SET net_value=net_value+1
        WHERE kiot_code='DN_CU' AND product_code='H190625'
    """)
    )
    assert {"C001", "C022"} <= publish(db, draft).failed
    bundles[0].source_refs.pop("stock_lines")
    result = process(db, DAY, bundles)
    assert result.status == "BLOCKED" and "W003" in result.failed
    assert (
        db.scalar(
            text("""
        SELECT status FROM check_result WHERE run_id=:id AND code='C007'
    """),
            {"id": result.id},
        )
        == "NOT_RUN"
    )


def test_inventory_reallocation_and_missing_zero_net_row(platform_db: Platform) -> None:
    db = platform_db.db
    bundles = samples().day(DAY)
    draft = stage(db, DAY, bundles)
    db.execute(
        text("""
        UPDATE v1_stock SET close_value=close_value+
        CASE WHEN product_code IN ('H010125','HL010126') THEN 1 ELSE -1 END
        WHERE kiot_code='DN_CU' AND product_code IN
        ('H010125','H010126','HL010125','HL010126')
    """)
    )
    blocked = publish(db, draft)
    assert {"C008", "C009", "C016", "C022"} <= blocked.failed
    assert {"C001", "C007"}.isdisjoint(blocked.failed)
    line = bundles[0].purchase_lines[0]
    bundles[0].purchase_lines[0] = line.model_copy(
        update={"return_value": line.gross_value, "net_value": 0}
    )
    empty = stage(db, DAY, bundles)
    db.execute(
        text("""
        DELETE FROM v1_purchase WHERE run_id=:id AND kiot_code='DN_CU' AND net_value=0
    """),
        {"id": empty.id},
    )
    assert {"C001", "C004", "C022"} <= publish(db, empty).failed


def test_rule_version_and_one_decision_per_product(platform_db: Platform) -> None:
    db = platform_db.db
    bundles = samples().day(DAY)
    hn = next(b for b in bundles if b.kiot_code == "HN")
    index = next(i for i, v in enumerate(hn.purchase_lines) if v.product_code == "N-dnKSV02")
    hn.purchase_lines[index] = hn.purchase_lines[index].model_copy(
        update={"category_path": "Hàng cũ"}
    )
    assert "C013" in process(db, DAY, bundles).failed
    cache = CatalogCache()
    result = process(db, DAY, samples().day(DAY), cache)
    assert result.status == "PUBLISHED"
    db.execute(text("UPDATE rule_config_version SET is_active=false"))
    db.execute(
        text("""
        INSERT INTO rule_config_version(version,config,note,is_active)
        SELECT 2,config||'{"version": 2, "temp_code_year_mode": "unknown"}'::jsonb,
               'Chế độ thử nghiệm',true FROM rule_config_version WHERE version=1
    """)
    )
    changed = process(db, DAY, samples().day(DAY), cache)
    assert changed.id != result.id and changed.status == "PUBLISHED"
    values = db.execute(
        text("""
        SELECT DISTINCT rule_version,import_year_label FROM v1_stock
        WHERE product_code='Mã tạm' ORDER BY 1
    """)
    ).all()
    assert [tuple(row) for row in values] == [(1, "2026"), (2, "Không xác định")]


def test_sales_without_sku_keep_distinct_source_rows(platform_db: Platform) -> None:
    """R28, R33. Không dùng mã trống chung để gộp các dòng bán khác bản chất."""
    db = platform_db.db
    bundles = samples().day(DAY)
    hn = next(b for b in bundles if b.kiot_code == "HN")
    for i, title in enumerate(("5 Ghế", "Ghế gỗ")):
        hn.sale_lines[i] = hn.sale_lines[i].model_copy(
            update={"product_code": "", "product_name": title, "category_path": ""}
        )
    result = process(db, DAY, bundles)
    assert result.status == "PUBLISHED"
    rows = db.execute(
        text("""
        SELECT source_ref,cu_moi,amount,warnings,cost_value FROM v1_sale
        WHERE product_code='' AND kiot_code='HN'
    """)
    ).all()
    assert len(rows) == 2
    assert {r.cu_moi for r in rows} == {"OLD", "NEW"}
    assert all("PRICE_NOT_FOUND" in r.warnings and r.cost_value is None for r in rows)
    assert {r.source_ref: r.amount for r in rows} == {
        hn.source_refs["sale_lines"][i]: hn.sale_lines[i].amount for i in range(2)
    }
