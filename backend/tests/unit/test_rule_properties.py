from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.modules.quan_tri.classification.defaults import load_defaults
from app.modules.quan_tri.rules.engine import RuleEngine
from app.modules.quan_tri.rules.models import KiotSpec, RuleLine
from app.modules.quan_tri.rules.normalize import fold
from app.modules.quan_tri.rules.prices import Price, PriceIndex

CONFIG = load_defaults()
KIOTS = {"second": KiotSpec(branch="DN", mode="FORCE_OLD")}
ENGINE = RuleEngine(CONFIG, KIOTS, date(2026, 12, 10))


@given(st.dates(min_value=date(2018, 1, 1), max_value=date(2026, 12, 10)))
def test_valid_dates_and_longest_prefix(day: date) -> None:
    row = RuleLine(kiot="second", code=f"tu{day:%d%m%y}K", name="Ghế")
    result = ENGINE.classify(row)
    assert result.buyer_name == "Tùng"
    assert result.import_date == day
    assert result.import_year_label == str(day.year)


@given(st.text(max_size=60), st.text(max_size=100))
def test_determinism(code: str, name: str) -> None:
    row = RuleLine(kiot="second", code=code, name=name)
    assert ENGINE.classify(row) == RuleEngine(CONFIG, KIOTS, date(2026, 12, 10)).classify(row)
    assert fold(fold(name)) == fold(name)


def test_unknown_kiot_fails_closed() -> None:
    with pytest.raises(ValueError):
        ENGINE.classify(RuleLine(kiot="other", code="X"))


def test_price_exact_match_and_missing_catalog() -> None:
    price = Price(kiot="second", code="X01", base_price=99, cost=20, has_image=True)
    prices = PriceIndex([price])
    assert prices.lookup("second", "X01").base_price == 99
    for key in [("second", "X0"), ("second", "X-01"), ("other", "X01")]:
        missing = prices.lookup(*key)
        assert missing.base_price is None and "PRICE_NOT_FOUND" in missing.warnings
    row = RuleLine(kiot="second", code="H010120", close_value=-5)
    result = ENGINE.classify(row, prices=prices)
    assert result.import_year_label == "Không còn KD"
    assert "PRICE_NOT_FOUND" in result.warnings


def test_ambiguous_prices_do_not_depend_on_order() -> None:
    a = Price(kiot="second", code="X", base_price=8, cost=1, has_image=True)
    b = Price(kiot="second", code="X", base_price=9, cost=1, has_image=True)
    for entries in [[a, b], [b, a, b]]:
        result = PriceIndex(entries).lookup("second", "X")
        assert result.base_price is None
        assert "DUPLICATE_CODE_PRICE" in result.warnings
    assert not PriceIndex([a, a]).lookup("second", "X").warnings


@pytest.mark.parametrize("cost", [0, None])
def test_zero_price_missing_cost_and_no_image_keep_sale(cost: int | None) -> None:
    price = Price(kiot="second", code="X", base_price=0, cost=cost, has_image=False)
    sale = RuleLine(kiot="second", code="X", source="02a", amount=-1, name="Bàn")
    result = ENGINE.classify(sale, prices=PriceIndex([price]))
    assert result.status == "COMPLETED"
    assert {"COST_MISSING", "NO_IMAGE", "PRICE_NOT_FOUND"} <= set(result.warnings)


@pytest.mark.parametrize(
    ("name", "group"),
    [
        ("Vật tư", "PENDING"),
        ("Vật tư máy lạnh", "G3"),
        ("Tủ có đèn LED", "G1"),
        ("Kệ tivi", "G1"),
        ("Bàn máy tính", "G1"),
        ("Kệ để máy tính", "G1"),
        ("Bàn mixer âm thanh", "G2"),
        ("Bánh xe ghế", "G1"),
        ("Mô tơ điện", "G3"),
        ("Bếp từ có LED", "G3"),
        ("Bếp từ hồng ngoại", "G3"),
        ("Biển hiệu điện tử", "G2"),
        ("Vật tư PCCC", "G3"),
        ("Máy dùng điện", "G3"),
        ("Phụ kiện chưa rõ", "PENDING"),
        ("Phụ kiện tủ lạnh", "G3"),
        ("Vật tư chưa rõ", "PENDING"),
        ("H190625 Kệ tivi có loa", "G1"),
    ],
)
def test_function_before_keyword(name: str, group: str) -> None:
    result = ENGINE.classify(RuleLine(kiot="second", code="H190625", name=name))
    assert result.product_group == group
    assert not result.blocks


def test_contradictory_catalog_and_missing_catalog() -> None:
    engine = RuleEngine(CONFIG, {"q": KiotSpec(branch="QN", mode="PER_ROW")}, date(2026, 1, 1))
    a = RuleLine(kiot="q", code="L210625", name="Ghế")
    b = a.model_copy(update={"brand": "Hàng mới"})
    with pytest.raises(ValueError, match="C013"):
        engine.classify_batch([a, b])
    with pytest.raises(ValueError, match="C013"):
        engine.classify_batch([a], [a, b])


def test_missing_product_year_is_configurable() -> None:
    row = RuleLine(kiot="second", code="H010120", close_value=1)
    config = CONFIG.model_copy(update={"missing_is_discontinued": False, "version": 2})
    result = RuleEngine(config, KIOTS, date(2026, 1, 1)).classify(row, prices=PriceIndex([]))
    assert result.import_year_label == "2020"
    assert result.rule_version == 2
    assert "PRICE_NOT_FOUND" in result.warnings


def test_internal_warning_is_kept_with_other_warnings() -> None:
    result = ENGINE.classify(RuleLine(kiot="second", code="X", source="02b", is_internal=True))
    assert set(result.warnings) == {"BUYER_UNKNOWN", "PRODUCT_GROUP_PENDING", "INTERNAL_TRANSFER"}


@pytest.mark.parametrize(
    ("code", "label"),
    [("HN-H300623", "2023"), ("CP300626", "2026"), ("HN-H010129", "Không xác định")],
)
def test_embedded_code_date(code: str, label: str) -> None:
    result = ENGINE.classify(RuleLine(kiot="second", code=code, name="Ghế"))
    assert result.import_year_label == label
    assert ("C019" in result.blocks) == (code == "HN-H010129")
    assert result.buyer_name == "Chưa xác định"


def test_accessory_excludes_new_label() -> None:
    result = ENGINE.classify(RuleLine(kiot="second", code="P-XYZ", name="Phụ kiện camera"))
    assert result.import_year_label == "Không xác định"
    assert result.product_group == "G2"


def test_qn_fallback_cannot_mask_future_code() -> None:
    engine = RuleEngine(CONFIG, {"q": KiotSpec(branch="QN", mode="PER_ROW")}, date(2026, 1, 1))
    result = engine.classify(RuleLine(kiot="q", code="L010129", name="30- Ghế"))
    assert "C019" in result.blocks and "FUTURE_YEAR" in result.warnings


def test_c013_retains_evidence_of_conflicting_source() -> None:
    engine = RuleEngine(CONFIG, {"q": KiotSpec(branch="QN", mode="PER_ROW")}, date(2026, 1, 1))
    master = RuleLine(kiot="q", code="SP001234", name="Ghế", source="PRODUCT")
    sale = RuleLine(kiot="q", code=master.code, name="Ghế (Hàng mới 100%)", source="02a")
    with pytest.raises(ValueError, match="C013"):
        engine.classify_batch([sale], [master])


def test_codes_only_help_if_name_is_generic() -> None:
    row = RuleLine(kiot="second", code="CAMERA", name="Phụ kiện")
    assert ENGINE.classify(row).product_group == "G2"
    assert ENGINE.classify(row.model_copy(update={"name": "Ghế"})).product_group == "G1"


@pytest.mark.parametrize("raw", ["An - 0900.000.123", " An  - 0900 000 123 ", "An - 0900000123"])
def test_strip_seller_phone(raw: str) -> None:
    row = RuleLine(kiot="second", code="H190625", name="Ghế", source="02a", seller=raw)
    assert ENGINE.classify(row).seller_name == "An"


def test_catalog_retains_rule_trace() -> None:
    product = RuleLine(kiot="second", code="H190625", name="Ghế", source="PRODUCT")
    sale = product.model_copy(update={"source": "02b"})
    result = ENGINE.classify_batch([sale], [product])[0]
    assert {"C013", "6.3.2", "R31", "R4", "5.1.02b"} <= set(result.rule_ids)


@given(
    st.dates(min_value=date(2018, 1, 1), max_value=date(2026, 12, 10)),
    st.dates(min_value=date(2018, 1, 1), max_value=date(2026, 12, 10)),
    st.sampled_from(["H", "HL"]),
)
def test_r22_priority_depends_on_buyer_or_year(code_day: date, name_day: date, prefix: str) -> None:
    row = RuleLine(kiot="second", code=f"H{code_day:%d%m%y}", name=f"{prefix}{name_day:%d%m%y} Ghế")
    result = ENGINE.classify(row)
    change_buyer = prefix == "HL"
    change_year = code_day.year != name_day.year
    chosen = name_day if change_buyer or change_year else code_day
    assert result.buyer_name == ("Hùng" if change_buyer else "Hoàng")
    assert result.import_date == chosen and result.import_year_label == str(chosen.year)
    assert ("R22" in result.rule_ids) == (change_buyer or change_year)
    assert ("BUYER_CODE_NAME_MISMATCH" in result.warnings) == change_buyer
    assert ("YEAR_CODE_NAME_MISMATCH" in result.warnings) == change_year
    assert not result.blocks
