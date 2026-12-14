"""§18. Độc lập thứ tự lấy ngày, không gọi dịch vụ ngoài."""

import json
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.demo.documents import generate_documents
from app.demo.generator import generate
from app.modules.quan_tri.sources.base import SrcSale
from app.modules.quan_tri.sources.demo import SIZES, START, DemoSource


def test_reproducible_read_movement_and_month_boundary() -> None:
    source = DemoSource(2026, {"DN_CU": 80})
    first = source.load("DN_CU", START)
    last = source.load("DN_CU", date(2026, 10, 31))
    november = source.load("DN_CU", date(2026, 11, 1))
    assert all(p.doc_date == november.data_date for p in november.purchase_lines)
    assert all(s.doc_date == november.data_date for s in november.sale_lines)
    opening = {s.product_code: s.open_qty for s in november.stock_lines}
    for row in last.stock_lines:
        assert opening[row.product_code] == row.close_qty
    assert first == source.load("DN_CU", START)
    assert november == DemoSource(2026, {"DN_CU": 80}).load("DN_CU", november.data_date)
    assert first != DemoSource(2027, {"DN_CU": 80}).load("DN_CU", START)


def test_stock_and_orders_are_supported_by_real_movements() -> None:
    source = DemoSource(2026, {k: 80 for k in SIZES})
    ordered = pending = 0
    for b in source.day(START + timedelta(days=9)):
        assert {p.doc_date for p in b.purchase_lines} == {
            START + timedelta(days=i) for i in range(10)
        }
        for row in b.stock_lines:
            assert row.in_qty == sum(
                p.qty for p in b.purchase_lines if p.product_code == row.product_code
            )
            assert row.out_qty == sum(
                s.qty
                for s in b.sale_lines
                if s.status == "COMPLETED" and s.product_code == row.product_code
            )
        for ref, sale in zip(b.source_refs["sale_lines"], b.sale_lines, strict=True):
            if sale.customer_code != "KH-QN":
                ordered += ref.startswith("DH")
                pending += sale.status == "PENDING"
            if sale.doc_code.startswith("TH"):
                assert sale.qty < 0 and sale.amount < 0
        invalid = b.sale_lines[0].model_dump() | {"amount": 1.5}
        with pytest.raises(ValidationError):
            SrcSale.model_validate(invalid)
    assert (ordered, pending) == (350, 140)


def test_demo_documents(tmp_path: Path) -> None:
    generate_documents(tmp_path)
    generate_documents(tmp_path)
    manifest = json.loads((tmp_path / "manifest.json").read_text())
    assert len({row["title"] for row in manifest}) == 20
    assert len({row["category"] for row in manifest}) == 3
    assert any(row["must_read"] and row["version"] == 2 for row in manifest)
    for row in manifest:
        with ZipFile(tmp_path / row["file"]) as archive:
            xml = ElementTree.fromstring(archive.read("word/document.xml"))
            assert row["title"] in list(xml.itertext())


def test_generator_requires_demo_before_connecting() -> None:
    for settings in (
        Settings(app_mode="production"),
        Settings(app_mode="demo", demo_password=None),
    ):
        with pytest.raises(ValueError, match="Cần chế độ demo"):
            generate(settings, 2026, START, START)
