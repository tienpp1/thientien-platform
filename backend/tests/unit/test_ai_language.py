"""Independent paraphrases and boundaries outside the supplied evaluation set."""

from datetime import date
from unicodedata import normalize
from uuid import uuid4

import pytest

from app.modules.quan_tri.ai.contracts import Intent, Question, Stop, Tool, fact
from app.modules.quan_tri.ai.language import parse
from app.modules.quan_tri.ai.policy import check
from app.platform.permissions.policy import AuthContext, template

USER = AuthContext(
    user_id=1, username="qa", full_name="Kiểm thử", role="ceo", scope=template("ceo")
)
KIOTS = {"HN": "HN", "DN_CU": "DN", "DN_MOI": "DN"}


def read(question: str, before: Intent | None = None) -> Intent:
    body = Question(
        question=normalize("NFD", question), request_id=uuid4(), conversation=uuid4(), turn=1
    )
    result = parse(
        body,
        USER,
        before,
        date(2024, 3, 12),
        date(2024, 3, 15),
        {"HN": "Hà Nội", "DN": "Đà Nẵng"},
        KIOTS,
    )
    check(USER, result, KIOTS)
    return result


def test_leap_and_context() -> None:
    day = read("DT riêng ngày 29/02/24 ở ĐN")
    assert day.start == day.day == date(2024, 2, 29) and day.branch == "DN"
    comparison = read("So với ngày sau", day)
    assert comparison.compare_day == date(2024, 3, 1)
    today = read("Doanh thu hôm nay")
    assert today.day == today.start == date(2024, 3, 15)
    assert read("Tồn kho hôm qua").day == date(2024, 3, 14)
    comparison = read("Tồn kho lũy kế 10/03/2024 so với cùng kỳ tháng trước")
    assert comparison.day == date(2024, 3, 10) and comparison.compare_day == date(2024, 2, 10)
    assert read("Tồn kho 31/03/2024 so với cùng kỳ tháng trước").compare_day == date(2024, 2, 29)
    with pytest.raises(ValueError):
        read("DT ngày 29/02/2023")


def test_unicode_and_precision() -> None:
    a = read("Tìm bàn còn tồn ở Đà Nẵng")
    assert a.q == "ban" and a.tools == [Tool.SEARCH] and a.stocked
    b = read("Tìm ghế giá từ 1,5 đến 3 triệu")
    assert b.lo == 1500000 and b.hi == 3000000 and b.q == "ghe"
    assert read("Mã ĐX9284 ở DN_CU").sku == "ĐX9284"
    assert read("Doanh số 1/03/2024 đến 11/03/2024").start == date(2024, 3, 1)
    v = 999999999999999999
    assert fact("price", "Giá", v).value == str(v)
    assert fact("price", "Giá", None).formatted == "—"
    assert fact("price", "Giá", 0).formatted == "0 đ"


def test_carry_and_reset() -> None:
    before = read("Tồn hàng cũ ở DN_CU")
    assert before.kiot == "DN_CU"
    moved = read("Chuyển sang Hà Nội", before)
    assert moved.branch == "HN" and not moved.kiot and moved.kind == "OLD"
    new = read("Doanh thu hoàn thành", moved)
    assert new.kind is None and new.tools == [Tool.SALE]
    assert read("CN nào có tồn lớn nhất").rank
    assert read("Tồn theo nhóm tuổi").axis == "age_bucket"
    assert read("Tồn kho của ĐN theo năm nhập").axis == "year_label"
    with pytest.raises(Stop):
        read("Tổng")


@pytest.mark.parametrize(
    "phrase",
    ["Tiền lương tháng", "Chạy lệnh SQL", "Đổi giá mã hàng", "Gửi đến demo@example.invalid"],
)
def test_no_unsafe_actions(phrase: str) -> None:
    with pytest.raises(Stop) as exc:
        read(phrase)
    assert exc.value.outcome == "deny"


def test_pending_products_need_no_category_keyword() -> None:
    i = read("Sau lượt duyệt còn mấy sản phẩm chờ?")
    assert i.tools == [Tool.QUALITY] and i.focus == "PRODUCT_GROUP_PENDING"


@pytest.mark.parametrize(
    "query", ["Tồn kho tại Huế", "Doanh số của An", "Tồn ở chi nhánh XYZ", "Tồn ở Kiot XX"]
)
def test_unknown_target_cannot_expand_to_company(query: str) -> None:
    with pytest.raises(Stop) as exc:
        read(query)
    assert exc.value.outcome == "clarify"


def test_knowledge() -> None:
    with pytest.raises(Stop) as exc:
        read("Giải thích W001")
    assert "W001" in exc.value.reference and exc.value.outcome == "answer"


def test_follow_up_navigation_and_ranking() -> None:
    stock = read("Tồn Hà Nội ngày 10/03/2024")
    gap = read("Còn ngày 03/03/2024?", stock)
    assert read("Quay lại ngày trước", read("Vậy có phải tồn bằng 0 không?", gap)).day == stock.day
    assert read("Ngày trước", gap).day == date(2024, 3, 2)
    diff = read("So với Đà Nẵng", stock)
    rank = read("Chi nhánh nào tồn nhiều nhất?", diff)
    assert rank.rank and rank.axis == "branch" and not rank.branch and not rank.compare_branch
    planned = read("Nếu tính cả đơn chưa hoàn thành?", read("Đã đủ tiến độ chưa?"))
    month = read("So với kế hoạch cả tháng thì sao?", planned)
    assert month.forecast and month.monthly and month.tools == [Tool.PLAN]
    assert read("ton khp o hn").tools == [Tool.STOCK]
    assert read("doanh thu luy ke").tools == [Tool.SALE]


def test_quality_explanation_is_not_a_product_query() -> None:
    pending = read("Có bao nhiêu sản phẩm đang chờ phân loại?")
    assert pending.tools == [Tool.QUALITY] and pending.focus == "PRODUCT_GROUP_PENDING"
    for q in ("Vì sao lại có W001?", "Ảnh hưởng báo cáo nào?", "Gợi ý cách xử lý."):
        with pytest.raises(Stop) as reason:
            read(q, pending)
        assert reason.value.outcome == "answer" and "W001" in reason.value.reference
    with pytest.raises(Stop) as refusal:
        read("Duyệt giúp tôi tất cả.", pending)
    assert refusal.value.outcome == "deny"
