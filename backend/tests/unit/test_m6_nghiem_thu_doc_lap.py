"""Independent M6 parser and scope checks on synthetic inputs. No application DB calls."""

from datetime import date
from unicodedata import normalize
from uuid import uuid4

import pytest

from app.modules.quan_tri.ai.contracts import Intent, Question, Stop, Tool
from app.modules.quan_tri.ai.language import parse
from app.modules.quan_tri.ai.policy import check_candidates
from app.platform.permissions.policy import AuthContext, template

CEO = AuthContext(user_id=1, username="qa1", full_name="CEO", role="ceo", scope=template("ceo"))
MANAGER = AuthContext(
    user_id=2,
    username="qa2",
    full_name="Quản lý Đà Nẵng",
    role="branch_manager",
    scope=template("branch_manager", ["DN"]),
)
BRANCHES = {"DN": "Đà Nẵng", "HN": "Hà Nội"}
KIOTS = {"DN_CU": "DN", "DN_MOI": "DN", "HN": "HN"}
D7, D8, D9 = date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)


def read(text: str, prev: Intent | None = None, user: AuthContext = CEO) -> Intent:
    req = Question(question=text, conversation=uuid4(), request_id=uuid4(), turn=1)
    intent = parse(req, user, prev, date(2026, 12, 10), date(2026, 12, 17), BRANCHES, KIOTS)
    check_candidates(user, intent, KIOTS)
    return intent


@pytest.mark.parametrize(
    ("phrase", "focus", "forecast"),
    [
        ("Đơn chờ toàn chuỗi", "pending", False),
        ("Đơn chờ toàn công ty", "pending", False),
        ("Don cho toan cong ty", "pending", False),
        ("Đơn chưa hoàn thành của công ty", "pending", False),
        ("Chỉ tính đơn chưa hoàn thành", "pending", False),
        ("Tính tổng giá trị đơn chờ", "pending", False),
        ("Tất cả đơn chờ", "pending", False),
        ("Chi nhánh nào có đơn chờ cao nhất toàn công ty", "pending", False),
        ("Chi nhánh nào có đơn chờ cao nhất toàn chuỗi", "pending", False),
        ("Doanh thu toàn công ty không tính đơn chờ", "", False),
        ("Doanh thu toàn công ty tính cả đơn chờ", "", True),
        ("Doanh thu dự kiến toàn công ty", "", True),
    ],
)
def test_pending_vs_forecast_in_context(phrase: str, focus: str, forecast: bool) -> None:
    first = read(phrase + " ngày 08/12/2026")
    prior = read("Còn ngày trước?", first)
    for item, day in ((first, 8), (prior, 7)):
        assert item.tools == [Tool.SALE]
        assert item.start == item.day == date(2026, 12, day)
        assert (item.focus, item.forecast) == (focus, forecast)


@pytest.mark.parametrize(
    ("subject", "focus", "forecast"),
    [
        ("giá trị đơn chưa hoàn thành", "pending", False),
        ("chỉ tính giá trị đơn chờ", "pending", False),
        ("doanh thu không bao gồm đơn chờ", "", False),
        ("doanh thu gồm cả đơn chờ", "", True),
    ],
)
@pytest.mark.parametrize(
    ("place", "branch"), [("toàn công ty", ""), ("toàn chuỗi", ""), ("tại Đà Nẵng", "DN")]
)
@pytest.mark.parametrize(
    ("period", "start"),
    [
        ("ngày 08/12/2026", D8),
        ("lũy kế tới ngày 08/12/2026", None),
        ("từ 5 đến 08/12/2026", date(2026, 12, 5)),
    ],
)
@pytest.mark.parametrize("plain", [False, True])
def test_independent_axes(
    subject: str,
    focus: str,
    forecast: bool,
    place: str,
    branch: str,
    period: str,
    start: date | None,
    plain: bool,
) -> None:
    if plain:
        text = f"{period}, {subject} {place}?"
        text = normalize("NFD", text.replace("Đ", "D").replace("đ", "d"))
        text = text.encode("ascii", "ignore").decode()
    else:
        text = normalize("NFD", f"{subject} {place} {period}?")
    item = read(text)
    assert item.tools == [Tool.SALE], text
    assert (item.focus, item.forecast) == (focus, forecast), text
    assert item.branch == branch and not item.kiot, text
    assert item.company == (branch == ""), text
    assert item.day == D8 and item.start == start, text
    assert item.internal is None and not item.rank and not item.axis, text
    assert not item.compare_branch and item.compare_day is None, text


@pytest.mark.parametrize(
    ("subject", "focus", "forecast"),
    [
        ("Tổng cộng tiền đơn chờ", "pending", False),
        ("Doanh thu loại trừ đơn chưa hoàn thành", "", False),
        ("Doanh thu tính cả đơn chưa hoàn thành", "", True),
    ],
)
def test_two_days_choose_requested_amount(subject: str, focus: str, forecast: bool) -> None:
    item = read(f"{subject} toàn công ty ngày 08/12/2026 so với ngày trước")
    assert item.tools == [Tool.SALE]
    assert item.day == item.start == D8 and item.compare_day == D7
    assert (item.focus, item.forecast) == (focus, forecast)


@pytest.mark.parametrize("place", ["toàn công ty", "toàn chuỗi"])
@pytest.mark.parametrize(
    ("subject", "focus", "forecast"),
    [
        ("đơn chưa hoàn thành", "pending", False),
        ("doanh thu hoàn thành", "", False),
        ("doanh thu dự kiến", "", True),
    ],
)
def test_explicit_company_ranking(place: str, subject: str, focus: str, forecast: bool) -> None:
    text = f"Chi nhánh nào có {subject} cao nhất {place} ngày 08/12/2026?"
    with pytest.raises(Stop) as exc:
        read(text, user=MANAGER)
    assert exc.value.outcome == "deny"
    item = read(text)
    assert item.tools == [Tool.SALE] and item.axis == "branch" and item.rank
    assert item.start == item.day == D8 and not item.branch
    assert (item.focus, item.forecast) == (focus, forecast)


def test_change_measure_then_change_scope() -> None:
    sale = read("Doanh thu không tính đơn chờ ngày 09/12/2026 ở Đà Nẵng")
    forecast = read("Nếu tính cả đơn chờ?", sale)
    pending = read("Chỉ tính đơn chưa hoàn thành", forecast)
    prior = read("Còn ngày trước?", pending)
    pair = read("So với Hà Nội?", prior)
    assert not sale.focus and not sale.forecast
    assert forecast.forecast and not forecast.focus
    for item in (sale, forecast, pending):
        assert item.day == item.start == D9
    for item in (pending, prior, pair):
        assert item.tools == [Tool.SALE] and item.branch == "DN"
        assert item.focus == "pending" and not item.forecast
    assert prior.day == prior.start == pair.day == pair.start == D8
    assert pair.compare_branch == "HN" and pair.compare_day is None


def test_explicit_company_scope_cannot_be_inferred_from_a_single_branch() -> None:
    allowed = read("Đơn chờ ngày 08/12/2026 tại Đà Nẵng", user=MANAGER)
    assert allowed.branch == "DN" and allowed.focus == "pending"
    for text in ("So với Hà Nội?", "Còn toàn công ty?"):
        with pytest.raises(Stop) as exc:
            read(text, allowed, MANAGER)
        assert exc.value.outcome == "deny"
    prior = read("Còn ngày trước?", allowed, MANAGER)
    assert prior.day == prior.start == D7 and prior.branch == "DN"
    assert prior.focus == "pending" and not prior.forecast


def test_transaction_and_plan_do_not_become_date_comparisons() -> None:
    buy = read("Cho tôi xem thu mua thuần đến 10/12/2026, không tính nhập nội bộ")
    transfer = read("Chỉ xem nhập nội bộ", buy)
    reset = read("Thu mua lũy kế", transfer)
    for item in (buy, transfer, reset):
        assert item.tools == [Tool.BUY] and item.day == date(2026, 12, 10)
        assert item.start is None and item.compare_day is None
    assert buy.internal is False and transfer.internal is True and reset.internal is None
    pace = read("Đến 10/12/2026 doanh thu còn thiếu bao nhiêu so với tiến độ?")
    assert pace.tools == [Tool.PLAN] and pace.compare_day is None
    assert not pace.buying and not pace.forecast
