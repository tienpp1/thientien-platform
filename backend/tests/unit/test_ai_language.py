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


@pytest.mark.parametrize(
    "question",
    [
        "Doanh thu ngày 08/12/2026",
        "Cho tôi xem doanh thu ngày 08/12/2026",
        "Cho toi xem doanh thu ngay 08/12/2026",
        "Tôi muốn xem thu mua ngày 08/12/2026",
    ],
)
def test_politeness_preserves_day(question: str) -> None:
    item = read(question)
    assert item.start == item.day == date(2026, 12, 8)
    assert item.compare_day is None


def test_day_after_polite_request() -> None:
    before = read("Cho tôi xem doanh thu ngày 09/12/2026 ở Đà Nẵng")
    item = read("Còn ngày trước?", before)
    assert item.branch == "DN"
    assert item.start == item.day == date(2026, 12, 8)


@pytest.mark.parametrize(
    "question",
    [
        "So sánh doanh thu ngày 08/12/2026 với ngày 07/12/2026",
        "Doanh thu ngày 08/12/2026 so với ngày trước",
        "Doanh thu riêng ngày 08/12/2026 so với 07/12/2026",
    ],
)
def test_compare_daily_values(question: str) -> None:
    item = read(question)
    assert item.start == item.day == date(2026, 12, 8)
    assert item.compare_day == date(2026, 12, 7)


@pytest.mark.parametrize(
    "question",
    [
        "Doanh thu tới ngày 08/12/2026",
        "Doanh thu đến ngày 08/12/2026",
        "Cho tôi xem doanh thu lũy kế tới ngày 08/12/2026",
        "Cho toi xem doanh thu luy ke toi ngay 08/12/2026",
    ],
)
def test_until_date_stays_cumulative(question: str) -> None:
    item = read(question)
    assert item.day == date(2026, 12, 8)
    assert item.start in (None, date(2026, 12, 1))
    assert item.compare_day is None


@pytest.mark.parametrize(
    ("phrase", "second"),
    [
        ("DT ngày 08/12/2026 so với ngày sau", date(2026, 12, 9)),
        ("So sanh DT ngay 08/12/2026 voi hom lien truoc", date(2026, 12, 7)),
        ("Tôi muốn đối chiếu thu mua ngày 08/12/2026 với ngày 07/12", date(2026, 12, 7)),
        ("Thu mua ngày 08/12/2026 so với ngày liền sau", date(2026, 12, 9)),
        ("Doanh thu ngày 08/12/2026 so với hôm trước", date(2026, 12, 7)),
    ],
)
def test_explicit_primary_day(phrase: str, second: date) -> None:
    i = read(phrase)
    assert i.day == i.start == date(2026, 12, 8)
    assert i.compare_day == second


@pytest.mark.parametrize(
    "phrase",
    [
        "Cho tôi xem doanh thu lũy kế đến ngày 08/12/2026 so với ngày trước",
        "So sánh doanh thu từ đầu tháng tới 08/12/26 với ngày 07/12",
        "DT den het ngay 08/12/2026 so voi hom lien truoc",
        "Thu mua tới ngày 08/12/2026 so với tới ngày 07/12/26",
    ],
)
def test_compare_month_to_date(phrase: str) -> None:
    i = read(phrase)
    assert i.start is None and i.day == date(2026, 12, 8)
    assert i.compare_day == date(2026, 12, 7)


def test_time_words_belong_to_date_expressions() -> None:
    d = date(2026, 12, 8)
    for q in ("Xem giúp tôi DT ngày", "Doanh thu của tôi ngày", "Tôi cần xem doanh số ngày"):
        assert read(q + " 08/12/26").start == d
    for q in ("Doanh thu từ 5 tới", "Cho tôi xem doanh thu từ ngày 5/12 tới hết ngày"):
        assert read(q + " 08/12/2026").start == d.replace(day=5)
    assert read("Tôi muốn xem doanh thu tới ngày 08/12/2026").start is None
    assert read("Thu mua đến hết 08/12/2026").start is None
    assert read("Cho tôi xem doanh thu ngày 8 tháng 12 năm 2026").start == d


def test_followup_boundary_and_branch_vs_time() -> None:
    d = read("Cho tôi xem doanh thu ngày 01/12/2026 ở Đà Nẵng so với ngày trước")
    assert d.day == d.start == date(2026, 12, 1)
    assert d.compare_day == date(2026, 11, 30)
    prev = read("Còn hôm liền trước?", d)
    assert prev.compare_day is None and prev.start == prev.day == d.compare_day
    branch = read("So với Hà Nội", prev)
    assert branch.compare_branch == "HN" and branch.compare_day is None
    changed = read("Thu mua ở Hà Nội ngày 01/01/2027 so với ngày trước", d)
    assert changed.branch == "HN" and not changed.compare_branch
    assert changed.compare_day == date(2026, 12, 31)
    assert read("DT ngày 01/03/24 so với ngày trước").compare_day == date(2024, 2, 29)
    relative = read("Doanh thu hôm nay so với hôm qua")
    assert relative.start == relative.day == date(2024, 3, 15)
    assert relative.compare_day == date(2024, 3, 14)
    kpi = read("Cho tôi xem thu mua ở Hà Nội đến 10/12/26 so với tiến độ", d)
    assert not kpi.compare_branch and not kpi.compare_day and kpi.branch == "HN"


@pytest.mark.parametrize(
    "phrase",
    [
        "Doanh thu ngày 08/12/26 so với",
        "So sánh doanh thu ngày 08/12/26",
        "Doanh thu ngày 08/12/26 so với tuần trước",
        "Doanh thu ngày 08/12/26 so với ngày trước và ngày sau",
        "Doanh thu từ 05/12 đến 08/12/26 so với ngày trước",
        "Doanh thu riêng ngày 08/12/26 so với lũy kế đến 07/12/26",
        "Doanh thu tối ngày 08/12/26",
        "DT ngày 08/12/26 so với đến ngày trước",
        "DT lũy kế đến ngày 08/12/26 so với riêng ngày trước",
        "DT lũy kế đến ngày 08/12/26 so với riêng ngày 07/12/26",
        "Doanh thu sáng ngày 08/12/26",
    ],
)
def test_no_silent_time_assumption(phrase: str) -> None:
    with pytest.raises(Stop) as exc:
        read(phrase)
    assert exc.value.outcome == "clarify"


def test_accents_and_qualifiers_do_not_leak_into_other_dates() -> None:
    end = date(2026, 12, 8)
    for q in (
        "Xem giúp tôi ngày",
        "Xem giup toi ngay",
        "của tôi ngày",
        "cua toi ngay",
        "đèn ngày",
        "đen ngày",
        "ngày",
    ):
        assert read(f"Doanh thu {q} 08/12/26").start == end
    assert read("Cho toi xem thu mua toi ngay 08/12/26").start is None
    assert read(
        "Doanh thu ngày 8 tháng 12 năm 2026 so với ngày 7 tháng 12"
    ).compare_day == end.replace(day=7)
    assert read("Chuyển sang ngày 08/12/26", read("Doanh thu đến hôm qua")).start == end
    assert read("Doanh thu tới hôm qua").start is None
    assert read("So sánh thu mua lũy kế ngày 08/12/26 với lũy kế ngày 07/12/26").start is None
    cumulative = read("Từ đầu tháng tới ngày 08/12/26 doanh thu bao nhiêu?")
    next_day = read("Còn hôm liền sau?", cumulative)
    assert next_day.day == date(2026, 12, 9) and next_day.start is None
    assert read("So với ngày 07/12?", next_day).start is None
    span = read("Doanh thu từ 05/12 đến 08/12/2026")
    for follow in ("So với ngày 07/12", "So với ngày trước", "So với cùng kỳ tháng trước"):
        with pytest.raises(Stop) as exc:
            read(follow, span)
        assert exc.value.outcome == "clarify"


@pytest.mark.parametrize(
    "question",
    [
        "Cho tôi xem doanh thu cho tới ngày 08/12/2026",
        "Doanh thu cho tới hôm qua",
        "Thu mua cho toi ngay 08/12/26",
    ],
)
def test_until_after_another_word(question: str) -> None:
    assert read(question).start is None


@pytest.mark.parametrize(
    "question",
    [
        "So sánh doanh thu ngày 08/12/26 với lũy kế ngày trước",
        "Doanh thu ngày 08 so với ngày trước",
        "Doanh thu của buổi tối 08/12/26",
        "Doanh thu ngày 08/12/26 so với ngày 7",
    ],
)
def test_incomplete_or_mixed_periods(question: str) -> None:
    with pytest.raises(Stop) as exc:
        read(question)
    assert exc.value.outcome == "clarify"


@pytest.mark.parametrize(
    "phrase",
    [
        "Tổng mua hàng cũ Đà Nẵng tháng 12/2026 đến ngày 10",
        "Kế hoạch bán tháng 12/2026 đến ngày 10",
        "Doanh thu tháng 12/2026 cho tới hết ngày 10",
        "Doanh thu từ đầu tháng 12/2026 tới ngày 10",
    ],
)
def test_month_before_day_is_a_complete_endpoint(phrase: str) -> None:
    item = read(phrase)
    assert item.day == date(2026, 12, 10)
    assert item.start is None and item.compare_day is None


@pytest.mark.parametrize("prefix", ["", "Cho tôi xem ", "Cho toi xem ", "Tôi muốn biết "])
@pytest.mark.parametrize(("metric", "tool"), [("doanh thu", Tool.SALE), ("thu mua", Tool.BUY)])
@pytest.mark.parametrize(
    ("when", "daily"),
    [
        ("ngày 08/12/2026", True),
        ("ngay 8/12/26", True),
        ("ngày 8 tháng 12 năm 2026", True),
        ("tới ngày 08/12/2026", False),
        ("đến hết ngày 8/12/26", False),
        ("tháng 12/2026 tới ngày 08", False),
    ],
)
def test_equivalent_periods_and_word_order(
    prefix: str, metric: str, tool: Tool, when: str, daily: bool
) -> None:
    day = date(2026, 12, 8)
    for question in (f"{prefix}{metric} {when} tại Đà Nẵng", f"{when}, {prefix}{metric} ở Da Nang"):
        item = read(question)
        assert item.tools == [tool] and item.day == day
        assert item.start == (day if daily else None)
        assert item.branch == "DN" and not item.compare_branch and item.compare_day is None
        assert item.internal is None and not item.forecast and not item.focus


@pytest.mark.parametrize(
    ("verb", "only"),
    [
        ("không tính", False),
        ("loại trừ", False),
        ("khong gom", False),
        ("chỉ", True),
        ("chi xem", True),
        ("chỉ tính", True),
        ("riêng", True),
    ],
)
def test_change_only_transaction_selector(verb: str, only: bool) -> None:
    for noun, tool in (("Thu mua", Tool.BUY), ("Doanh thu", Tool.SALE)):
        for q in (
            f"{noun} ngày 08/12/2026 {verb} nội bộ ở Đà Nẵng",
            f"Tại Đà Nẵng, {verb} nội bộ, {noun} ngay 8/12/26",
        ):
            item = read(q)
            assert item.tools == [tool] and item.internal is only
            assert item.day == item.start == date(2026, 12, 8) and item.branch == "DN"
            assert item.compare_day is None and not item.forecast and not item.focus


@pytest.mark.parametrize("metric", ["Doanh thu", "Tiến độ bán hàng"])
@pytest.mark.parametrize(
    "suffix",
    ["không tính đơn chờ", "khong gom don chua hoan thanh", "loại trừ đơn chưa hoàn thành"],
)
def test_excluding_pending_is_not_a_forecast(metric: str, suffix: str) -> None:
    original = read(f"{metric} đến 08/12/2026 tại Đà Nẵng tính cả đơn chờ")
    assert original.forecast
    item = read(suffix, original)
    assert item.tools == original.tools and item.branch == "DN"
    assert item.day == original.day and item.start is None
    assert not item.forecast and not item.focus


@pytest.mark.parametrize(
    ("metric", "focus", "forecast"),
    [
        ("Đơn chưa hoàn thành", "pending", False),
        ("Doanh thu dự kiến", "", True),
        ("Doanh thu không tính đơn chờ", "", False),
        ("Tiền bán dự kiến của hàng mua", "resale", False),
    ],
)
def test_followup_keeps_measure_until_explicit_change(
    metric: str, focus: str, forecast: bool
) -> None:
    first = read(metric + " ngày 09/12/2026 ở Đà Nẵng")
    prior = read("Còn ngày trước?", first)
    compare = read("So với Hà Nội?", prior)
    for item in (first, prior, compare):
        assert item.focus == focus and item.forecast is forecast
    assert compare.day == compare.start == date(2026, 12, 8)
    assert compare.branch == "DN" and compare.compare_branch == "HN"
    changed = read("Doanh thu hoàn thành", compare)
    assert not changed.focus and not changed.forecast


@pytest.mark.parametrize(
    "question",
    [
        "Doanh thu cộng thêm các đơn chờ",
        "Doanh thu cộng đơn chưa hoàn thành",
        "Doanh thu gồm cả đơn chờ",
        "Doanh thu cộng tất cả đơn chờ",
        "Doanh thu bao gồm tiền đơn chờ",
    ],
)
def test_inclusion_is_bound_to_pending_orders(question: str) -> None:
    result = read(question)
    assert result.tools == [Tool.SALE] and result.forecast and not result.focus


@pytest.mark.parametrize(
    "question",
    [
        "Thêm đơn chờ",
        "Doanh thu cộng thêm đơn chờ rồi thêm sản phẩm",
        "Thêm người dùng vào công ty",
    ],
)
def test_arithmetic_does_not_allow_writes(question: str) -> None:
    with pytest.raises(Stop) as error:
        read(question)
    assert error.value.outcome == "deny"


def test_pending_and_internal_filters_are_independent() -> None:
    current = read("Đơn chờ ngày 08/12/26 tại Đà Nẵng")
    by_transfer = read("Chỉ xem điều chuyển nội bộ", current)
    assert by_transfer.internal is True and by_transfer.focus == "pending"
    cleared = read("Bỏ lọc nội bộ", by_transfer)
    assert cleared.internal is None and cleared.focus == "pending"
    assert cleared.day == cleared.start == current.day and cleared.branch == "DN"
    both = read("Doanh thu tính cả đơn chờ nhưng loại điều chuyển nội bộ")
    assert both.internal is False and both.forecast
    assert read("Không tính đơn chờ", both).internal is False


def test_metric_conflicts_and_distinct_topics() -> None:
    with pytest.raises(Stop) as error:
        read("Doanh thu dự kiến nhưng chỉ tính tiền đơn chờ")
    assert error.value.outcome == "clarify"
    assert read("Báo cáo có mấy đồng chờ hoàn thành?").focus == "pending"
    plan = read("Kế hoạch thu mua đến 08/12/2026")
    pending = read("Chỉ tính tiền đơn chờ ngày 07/12/2026", plan)
    assert pending.tools == [Tool.SALE] and pending.focus == "pending"
    assert pending.day == pending.start == date(2026, 12, 7)
    assert not pending.buying


@pytest.mark.parametrize(
    ("query", "metric"),
    [
        ("Kế hoạch doanh thu toàn chuỗi tháng 12/2026", "sales_plan"),
        ("Chỉ tiêu mua tháng 12/2026 của công ty", "purchase_plan"),
        ("Tiến độ bán đến 10/12/2026", "sales_pace"),
        ("Đến 10/12/2026 thu mua cần đạt bao nhiêu?", "purchase_required"),
        ("Doanh thu còn thiếu bao nhiêu so với tiến độ?", "sales_gap"),
    ],
)
def test_plan_primary_survives_scope_change(query: str, metric: str) -> None:
    plan = read(query)
    assert plan.tools == [Tool.PLAN]
    assert plan.measure(Tool.PLAN) == metric
    assert read("Còn Đà Nẵng?", plan).measure(Tool.PLAN) == metric


def test_plan_follow_up_with_pending_orders_uses_forecast_gap() -> None:
    gap = read("Còn thiếu bao nhiêu so với tiến độ bán?")
    result = read("Nếu tính đơn chưa hoàn thành thì sao?", gap)
    assert result.tools == [Tool.PLAN] and result.measure(Tool.PLAN) == "forecast_gap"


def test_explicit_top_branches_is_not_an_unscoped_total() -> None:
    top = read("Top 1 chi nhánh theo tiền đơn chờ toàn công ty ngày 07/12/2026")
    assert top.axis == "branch" and top.rank and top.company and top.limit == 1


def test_overview_periods_keep_scope_and_release_daily_context() -> None:
    year = read("Doanh thu năm 2026 tại Đà Nẵng?")
    assert year.summary_year == 2026 and year.branch == "DN"
    month = read("Còn tháng 12?", year)
    assert (month.summary_month, month.branch) == (12, "DN")
    assert read("Tiến độ thu mua?", month).summary_month == 12
    assert read("Ngày 08/12/2026 đơn chờ", month).summary_month is None
    assert read("Doanh thu ngày 8 tháng 12 năm 2026").summary_year is None


@pytest.mark.parametrize("name", ["Quy Nhơn", "quy nhon", "QN", "Hà Nội"])
def test_overview_period_is_not_a_word_in_branch(name: str) -> None:
    branches = {"HN": "Hà Nội", "QN": "Quy Nhơn"}
    kiots = {**KIOTS, "QN": "QN"}

    def ask(text: str, previous: Intent | None = None) -> Intent:
        return parse(
            Question(question=text, request_id=uuid4(), conversation=uuid4(), turn=1),
            USER,
            previous,
            date(2026, 12, 10),
            date(2026, 12, 21),
            branches,
            kiots,
        )

    code = "HN" if name == "Hà Nội" else "QN"
    year = ask(f"Tổng quan năm 2026 tại {name}")
    assert (year.summary_year, year.summary_month, year.branch) == (2026, None, code)
    month = ask("Còn tháng 11?", year)
    assert (month.summary_year, month.summary_month, month.branch) == (2026, 11, code)
    assert ask(f"{name} tổng quan tháng 10/2026").summary_month == 10
    with pytest.raises(Stop, match="quý"):
        ask(f"Tổng quan quý 4 năm 2026 tại {name}")
