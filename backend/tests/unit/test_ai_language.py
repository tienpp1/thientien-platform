"""Independent paraphrases and boundaries outside the supplied evaluation set."""

from datetime import date
from unicodedata import normalize
from uuid import uuid4

import pytest

from app.modules.quan_tri.ai.contracts import Intent, Question, Stop, Tool, fact
from app.modules.quan_tri.ai.language import parse
from app.modules.quan_tri.ai.policy import check, check_candidates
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
    check_candidates(USER, result, KIOTS)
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


@pytest.mark.parametrize("first", ["05/12", "05/12/2026", "5", "5/12/26"])
def test_inclusive_period_with_shared_month_or_year(first: str) -> None:
    item = read(f"Doanh thu từ {first} đến 10/12/2026")
    assert (item.start, item.day) == (date(2026, 12, 5), date(2026, 12, 10))


def test_single_day_versus_cumulative() -> None:
    previous = read("Doanh thu riêng ngày 09/12/2026")
    single = read("Con ngay truoc?", previous)
    assert single.start == single.day == date(2026, 12, 8)
    assert read("Còn ngày trước?", read("DT lũy kế đến 09/12/2026")).start is None
    assert read("So với 07/12/2026", single).start == single.day
    assert read("DT từ 3 đến 6 tháng 12 năm 2026").start == date(2026, 12, 3)
    for question in (
        "DT từ 31/11 đến 10/12/2026",
        "DT từ 30/11 đến 10/12/2026",
        "DT từ 11 đến 10/12/26",
        "DT từ 05/12/202 đến 10/12/26",
    ):
        with pytest.raises((Stop, ValueError)):
            read(question)


@pytest.mark.parametrize(
    "verb", ["không tính", "loại trừ", "không bao gồm", "tru", "bo qua", "khong ke"]
)
def test_internal_negation(verb: str) -> None:
    for metric, topic in [("DT", "điều chuyển"), ("Thu mua thuần", "nhập")]:
        i = read(f"{metric} lũy kế {verb} {topic} nội bộ")
        assert i.internal is False


def test_internal_context_changes() -> None:
    only = read("Chỉ lấy nhập nội bộ tại DN_CU đến 10/12/2026")
    assert only.internal
    outside = read("Khong tinh noi bo", only)
    assert outside.internal is False and outside.kiot == "DN_CU" and outside.day == only.day
    again = read("Chỉ lấy nội bộ", outside)
    assert again.internal and again.tools == [Tool.BUY]
    reset = read("Bỏ lọc nội bộ", again)
    assert reset.internal is None and reset.kiot == "DN_CU"
    assert not read("Doanh thu lũy kế", only).internal


@pytest.mark.parametrize(
    "phrase",
    [
        "Chỉ nội bộ",
        "Doanh thu bao gồm điều chuyển nội bộ",
        "Thu mua chỉ lấy và loại trừ nhập nội bộ",
        "Tồn kho nội bộ",
        "Thu mua không loại trừ nhập nội bộ",
        "Doanh thu và nhập nội bộ",
        "Doanh thu chỉ lấy nội bộ nhưng không tính nội bộ",
    ],
)
def test_no_guess_for_internal(phrase: str) -> None:
    with pytest.raises(Stop) as error:
        read(phrase)
    assert error.value.outcome == "clarify"


def test_transaction_scope_is_local_to_the_predicate() -> None:
    assert read("Chỉ xem doanh thu không tính điều chuyển nội bộ").internal is False
    assert read("Chỉ lấy nội bộ", read("DT lũy kế")).internal is True
    assert read("Doanh thu lũy kế không tính các giao dịch nội bộ").internal is False
    for phrase in (
        "Doanh thu điều chuyển nội bộ",
        "Thu mua thuần nhập nội bộ",
        "DT không tính hàng mới, bao gồm điều chuyển nội bộ",
    ):
        with pytest.raises(Stop):
            read(phrase)


def test_movement_is_a_closed_hint_not_a_tool() -> None:
    for q in ("Tien hang xuat ban den 10/12/2026", "Gia tri hang da tieu thu tai HN"):
        parsed = read(q)
        assert not parsed.tools and parsed.movement and "movement" not in parsed.model_dump()
        with pytest.raises(Stop):
            check(USER, parsed, KIOTS)
    for q in (
        "Giá trị hàng bán ra và gom về",
        "Giá trị hàng gom về kèm ghi chú",
        "Bán ra",
        "Tiền hàng gom về của người mới",
    ):
        with pytest.raises(Stop):
            read(q)


@pytest.mark.parametrize(
    "phrase",
    [
        "DT lũy kế không tính cả điều chuyển nội bộ",
        "DT trừ phần chuyển nội bộ",
        "DT bỏ các phiếu điều chuyển nội bộ",
        "Thu mua không tính các đơn nhập nội bộ",
        "Thu mua loại ra phần nhập nội bộ",
    ],
)
def test_exclusion_stays_exclusion(phrase: str) -> None:
    assert read(phrase).internal is False


@pytest.mark.parametrize(
    "phrase",
    [
        "Thu mua thuần có tính nhập nội bộ không?",
        "Doanh thu riêng ngày 10/12/2026, bao gồm cả nội bộ",
        "Thu mua bỏ lọc nội bộ và chỉ lấy giao dịch nội bộ",
        "Không tính nhập nội bộ và cộng cả điều chuyển nội bộ",
        "Thu mua từ 5 đến 10",
        "Doanh thu từ 05/12 đến 10/12/2",
        "Doanh thu từ 05/12 đến 10/12/2026 so với 09/12/2026",
    ],
)
def test_unclear_or_incomplete_selection(phrase: str) -> None:
    with pytest.raises((Stop, ValueError)):
        read(phrase)


def test_progress_is_not_a_date_and_follow_up_preserves_day() -> None:
    for topic in ("so voi tien do", "so với mức cần đạt", "so với kế hoạch"):
        kpi = read("Đến 10/12/2026 thu mua còn thiếu bao nhiêu " + topic)
        assert kpi.tools == [Tool.PLAN] and kpi.buying and kpi.compare_day is None
    day = read("Doanh thu riêng ngày 09/12/2026 ở Đà Nẵng")
    before = read("Hôm liền trước thì sao?", day)
    assert before.day == before.start == date(2026, 12, 8) and before.branch == "DN"
    other = read("Chuyển sang Hà Nội", before)
    assert other.start == before.start and other.branch == "HN"
    assert read("Lũy kế tới ngày đó", other).start is None
    pair = read("So với ngày 07/12", before)
    assert pair.day == before.day and pair.compare_day == date(2026, 12, 7)
    assert read("Doanh thu riêng ngày 10/12/2026 so với 08/12").compare_day == before.day
    assert read("Thu mua lũy kế", before).start is None
    assert read("Doanh thu từ ngày 5 đến ngày 10/12/26").start == date(2026, 12, 5)


def test_default_sales_resets_internal_and_new_chat_has_no_context() -> None:
    transfer = read("Chỉ xem điều chuyển nội bộ tại Hà Nội đến 10/12/2026")
    assert transfer.internal and transfer.tools == [Tool.SALE]
    assert read("Tách theo chi nhánh", transfer).internal
    regular = read("Doanh thu lũy kế", transfer)
    assert regular.internal is None and regular.branch == "HN"
    with pytest.raises(Stop):
        read("Còn ngày trước?")
    comparison = read("Thu mua Đà Nẵng từ 05/12 đến 10/12/2026 so với Hà Nội")
    assert comparison.branch == "DN" and comparison.compare_branch == "HN"
    assert comparison.start == date(2026, 12, 5) and comparison.compare_day is None


@pytest.mark.parametrize(
    "phrase",
    [
        "Riêng nhập nội bộ đến 10/12/2026",
        "Thu mua chỉ xem riêng phần nhập nội bộ đến ngày 10/12/2026",
        "Doanh thu riêng ở Hà Nội đến 10/12/2026",
        "Doanh thu tách riêng theo chi nhánh đến 10/12/2026",
    ],
)
def test_only_scope_does_not_mean_single_day(phrase: str) -> None:
    item = read(phrase)
    assert item.start is None and item.day == date(2026, 12, 10)
    if "nội bộ" in phrase:
        assert item.internal is True
    for q in ("DT riêng 10/12/26", "Thu mua riêng ngày 10/12/26"):
        assert read(q).start == item.day


def test_purchase_default_after_transfer_turn() -> None:
    only = read("Chỉ xem nhập nội bộ đến 10/12/2026")
    assert read("Còn Đà Nẵng?", only).internal
    assert read("Thu mua lũy kế", only).internal is None
    assert read("Thu mua không bao gồm giá trị nhập nội bộ", only).internal is False
    assert read("Doanh thu trừ giá trị điều chuyển nội bộ").internal is False
