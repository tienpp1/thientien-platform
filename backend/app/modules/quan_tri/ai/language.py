"""Vietnamese period, scope and follow-up resolution. No model-generated SQL or values."""

import re
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from app.platform.permissions.policy import AuthContext

from ..rules.normalize import clean, fold
from .contracts import Intent, Movement, Question, Stop, Tool
from .knowledge import lookup
from .policy import check_branch, deny


def contains(text: str, pattern: str) -> bool:
    return bool(re.search(rf"\b(?:{pattern})\b", text))


# Accept either the time word or its ASCII spelling. A different accented
# word ("tôi", "đèn", "thắng", …) is a boundary, even next to a date.
_TIME_WORDS = {fold(word): word for word in ("tới", "đến", "từ", "tháng", "hôm", "trước", "sau")}


def _time_token(match: re.Match[str]) -> str:
    word = match[0]
    plain = fold(word)
    if plain in _TIME_WORDS and word not in (plain, _TIME_WORDS[plain]):
        return "_"
    return plain


def _time_text(raw: str, today: date) -> str:
    """Keep Vietnamese homographs distinct in the time grammar only (§8.1, §12)."""
    original = clean(raw).casefold()
    if re.search(r"\b(?:tối|sáng|chiều|đêm) (?:ngày|hôm|\d{1,2}/)", original):
        raise Stop("clarify", "Nguồn báo cáo chỉ có số theo ngày. Bạn muốn xem cả ngày nào?")
    s = re.sub(r"\w+", _time_token, original)
    # "Cho tới ngày" is an endpoint. In "cho toi xem", the verb already
    # separates the pronoun from the date. Only mask possessives and requests
    # for help that may put the unaccented pronoun right beside "ngay".
    s = re.sub(r"\b(giup|dum|cua|chung) toi\b", r"\1 _", s)
    if contains(s, r"buoi (?:sang|chieu|toi)|ban dem"):
        raise Stop("clarify", "Bạn muốn xem số liệu cho cả ngày nào?")
    s = re.sub(r"(\d{1,2}) thang (\d{1,2}) nam (\d{4})", r"\1/\2/\3", s)
    s = re.sub(r"\b(ngay|hom) (\d{1,2}) thang (\d{1,2})\b", r"\1 \2/\3", s)
    # Absolute deictic dates use the business clock. “Ngày trước” instead
    # refers to a date in this request or to the last conversational anchor.
    for pattern, offset in ((r"(?:ngay )?hom nay", 0), (r"(?:ngay )?hom qua", -1), ("ngay mai", 1)):
        s = re.sub(rf"\b{pattern}\b", f"ngay {today + timedelta(days=offset):%d/%m/%Y}", s)
    return re.sub(r"\b(?:hom|ngay) (?:lien |ke )?(truoc|sau)\b", r"ngay \1", s)


def _date_mode(prefix: str) -> str:
    """Qualify a date by the words directly introducing it, never by a global token."""
    if re.search(r"\b(?:den|toi|chot)(?: het)?(?: cuoi)?(?: ngay| hom| moc)?\s*$", prefix):
        return "cumulative"
    if re.search(r"\b(?:ngay|hom|rieng)(?: la)?\s*$", prefix):
        return "daily"
    return ""


def periods(raw: str, today: date, last: date, i: Intent) -> None:
    """§8.1. Resolve the primary period, then the comparison against that anchor."""
    s = _time_text(raw, today)
    prev = i.day or last
    if (
        not i.tools or Tool.SALE in i.tools or Tool.BUY in i.tools or Tool.PLAN in i.tools
    ) and re.search(
        r"\btu (?:ngay )?\d{1,2}(?:/\d{1,2}(?:/\d{2,4})?)? (?:den|toi) (?:ngay )?\d{1,2}(?![\d/])",
        s,
    ):
        raise Stop("clarify", "Hãy nêu tháng và năm ở ngày kết thúc khoảng cần xem.")
    # A day without a month can only start at a token boundary, never after "/".
    s = re.sub(
        r"(?<![\w/])(\d{1,2})\s*(?:(?:den|toi)(?: het)?(?: ngay)?|[-\u2013])\s*"
        r"(\d{1,2}/\d{1,2}(?:/(?:\d{4}|\d{2}))?)(?![\d/])",
        lambda m: m[1] + m[2][m[2].index("/") :] + " den " + m[2],
        s,
    )
    # A month may precede an endpoint ("tháng 12/2026 đến ngày 10").
    # Resolve it before rejecting genuinely incomplete numeric dates.
    s = re.sub(
        r"\bthang (\d{1,2})(?:[/ ](?:nam )?(\d{4}))? (?:cho )?(?:den|toi)(?: het)? "
        r"ngay (\d{1,2})(?![\d/])",
        lambda m: f"den ngay {m[3]}/{m[1]}/{m[2] or prev.year}",
        s,
    )
    if re.search(r"\bngay \d{1,2}(?![\d/])", s):
        raise Stop("clarify", "Hãy nêu đủ ngày và tháng cho từng mốc cần xem.")
    matches = list(re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?(?![\d/])", s))
    # Don't quietly discard malformed components of a date interval.
    without_months = re.sub(r"\bthang \d{1,2}/\d{4}\b", "", s)
    if len(matches) != len(re.findall(r"(?<![\d/])\d+/\d+(?:/\d+)*", without_months)):
        raise ValueError
    shared_year = next((m[3] for m in reversed(matches) if m[3]), str(prev.year))
    dates = [
        date(int(year) + (2000 if len(year) == 2 else 0), int(m[2]), int(m[1]))
        for m in matches
        for year in [m[3] or shared_year]
    ]
    if len(dates) > 2:
        raise ValueError
    daily = i.start == prev
    total = r"luy ke|tu dau thang"
    cumulative = contains(s, total)
    relative = list(re.finditer(r"\bngay (truoc|sau)\b", s))
    comparing = contains(s, "so sanh|so voi|doi chieu voi")
    ambiguous = Stop("clarify", "Bạn muốn so sánh hai ngày nào? Hãy nêu rõ riêng ngày hay lũy kế.")
    if contains(s, "khong (?:tinh )?luy ke"):
        raise Stop("clarify", "Bạn muốn xem riêng ngày nào hay một khoảng ngày?")
    if len(relative) > 1 or (relative and len(dates) > 1):
        raise ambiguous
    if dates:
        prior_start = i.start
        i.day = dates[0]
        i.start = None
        before = s[: matches[0].start()]
        mode = _date_mode(before)
        if relative:
            qualifier = s[matches[0].end() : relative[0].start()]
            if mode == "daily" and not contains(before, total) and contains(qualifier, total):
                raise ambiguous
        if len(dates) == 2:
            between = s[matches[0].end() : matches[1].start()]
            if re.match(r"\s*(?:(?:den|toi)\b|[-\u2013])", between):
                i.start, i.day = dates
            elif comparing or contains(between, "voi|doi chieu"):
                i.compare_day = dates[1]
                other = _date_mode(between)
                # A shared "lũy kế" qualifies the pair. An explicit switch
                # between granularities cannot be represented by one Intent.
                if (
                    mode == "daily"
                    and not contains(before, total)
                    and (other == "cumulative" or contains(between, total))
                ) or (
                    (mode == "cumulative" or contains(before, total))
                    and contains(between, "rieng ngay|rieng hom")
                ):
                    raise ambiguous
                mode = mode or other
            else:
                raise ambiguous
        elif contains(s, "cung ky thang truoc"):
            end = i.day.replace(day=1) - timedelta(days=1)
            i.compare_day = end.replace(day=min(i.day.day, end.day))
        elif re.search(r"\b(?:so voi|doi chieu voi) (?:ngay |moc )?$", before):
            # A follow-up supplies only the second date. Inherit the first
            # period's granularity, including a cumulative period on day one.
            if not daily and prior_start and prior_start.day != 1:
                raise ambiguous
            i.compare_day, i.day = i.day, prev
            mode = "daily" if daily else "cumulative"
        if (
            not i.start
            and not cumulative
            and mode == "daily"
            and (Tool.SALE in i.tools or Tool.BUY in i.tools or i.movement)
        ):
            i.start = i.day
    elif contains(s, "thang nay"):
        i.day, i.start = today, None
    elif contains(s, "quay lai (?:moc|ngay) (?:truoc|vua xem)") and i.prior_day:
        i.day, i.start = i.prior_day, i.prior_day if daily else None
        relative = []
    elif contains(s, "cung ky|thang truoc"):
        end = prev.replace(day=1) - timedelta(days=1)
        when = end.replace(day=min(prev.day, end.day)) if contains(s, "cung ky") else end
        if comparing or contains(s, "cung ky"):
            i.compare_day = when
        else:
            i.day, i.start = when, None
    elif m := re.search(r"\bthang (\d{1,2})(?:[/ ](?:nam )?(\d{4}))?\b", s):
        year, month = int(m[2] or prev.year), int(m[1])
        n = monthrange(year, month)[1]
        d = re.search(r"(\d+) ngay dau thang|tuan dau thang", s)
        day = int(d[1] or 7) if d else (last.day if (year, month) == (last.year, last.month) else n)
        i.day = date(year, month, day)
        i.start = None
    elif contains(s, "gan nhat|moi nhat"):
        i.day = last
        i.start = None
    else:
        i.day = prev
    if len(dates) < 2 and cumulative:
        i.start = None
    if relative:
        marker = relative[0]
        anchor = i.day or prev
        when = anchor + timedelta(days=1 if marker[1] == "sau" else -1)
        if comparing or (matches and contains(s[matches[0].end() :], "voi")):
            qualifier = s[matches[0].end() if matches else 0 : marker.start()]
            if (i.start == anchor and _date_mode(qualifier) == "cumulative") or (
                i.start != anchor and contains(qualifier, "rieng")
            ):
                raise ambiguous
            if i.compare_day or (i.start and i.start != anchor):
                raise ambiguous
            if matches and marker.start() < matches[0].end():
                raise ambiguous
            i.compare_day = when
        elif dates:
            raise ambiguous
        else:
            i.day = when
            if contains(s, "rieng ngay") or (daily and not cumulative):
                i.start = when
            else:
                i.start = None
    if (
        comparing
        and not (i.compare_day or i.compare_branch)
        and (Tool.SALE in i.tools or Tool.BUY in i.tools or Tool.STOCK in i.tools or i.movement)
        and len(i.tools) <= 1
    ):
        raise ambiguous
    if i.compare_day and i.start and i.start != i.day and i.start.day != 1:
        raise Stop("clarify", "Hãy chọn hai ngày riêng hoặc hai mốc lũy kế để so sánh.")
    if i.compare_day is not None and i.compare_day == i.day:
        raise Stop("clarify", "Bạn muốn so sánh hai ngày nào khác nhau?")
    if i.start and i.day:
        if i.start > i.day:
            raise ValueError
        if i.start.replace(day=1) != i.day.replace(day=1):
            raise Stop("clarify", "Hãy chọn một kỳ trong tháng để đối chiếu với báo cáo lũy kế.")


def internal_filter(s: str, i: Intent) -> None:
    """§7. None follows the published policy, False excludes, True isolates transfers."""
    if not contains(s, "noi bo"):
        if contains(s, "thuan|bo loc|theo bao cao|mac dinh|doanh thu|doanh so|dt") or (
            i.tools == [Tool.BUY] and contains(s, "(?<!nguoi )(?<!theo )thu mua|tong mua|mua hang")
        ):
            i.internal = None
        return
    unclear = Stop("clarify", "Bạn muốn xem riêng giao dịch nội bộ hay loại chúng khỏi số liệu?")
    if len(i.tools) != 1 or i.tools[0] not in (Tool.SALE, Tool.BUY):
        raise unclear
    if s.count("noi bo") > 1:
        raise unclear
    if contains(s, "bo loc(?: giao dich| nhap| dieu chuyen)? noi bo"):
        i.internal = None
        return
    # Bind negation to the transaction, not to a category ("loại hàng")
    # or a different predicate ("chỉ xem doanh thu ... không tính ...").
    obj = (
        r" (?:(?:ca|cac|khoan|gia tri|dong|giao dich|phieu|don|hang|phan|nhap|"
        r"dieu chuyen|chuyen|thu mua|ban) )*noi bo"
    )
    exclude = contains(
        s,
        r"(?:khong (?:tinh|cong|gom|bao gom|ke|lay|xem)|loai(?: tru| ra| bo)?|tru|bo(?: qua)?)"
        + obj,
    )
    only = contains(s, r"(?:chi(?: lay| xem| tinh| gom| hien thi)?|tach rieng|rieng)" + obj)
    if contains(s, "chi (?:lay|xem|tinh) va (?:loai|tru|bo qua)"):
        raise unclear
    if (only and exclude) or contains(s, "khong (?:loai|tru|bo qua)|khong chi|khong phai"):
        raise unclear
    if exclude:
        i.internal = False
    elif contains(s, "(?:tinh|ke|cong|gom) ca|bao gom|cong them|kem theo|tinh them"):
        raise Stop(
            "clarify",
            "Bạn muốn xem theo bản phát hành hay xem riêng giao dịch nội bộ?",
        )
    elif only or (
        contains(s, "nhap noi bo|dieu chuyen noi bo")
        and not contains(s, "doanh thu|doanh so|thu mua thuan")
    ):
        if contains(s, "khong|ngoai tru|bo di|loai tru|ngoai|tru|tinh luon|bao ca"):
            raise unclear
        i.internal = True
    else:
        raise unclear


# Match the operator next to its object. "công ty", "tính tổng" and
# "tất cả đơn chờ" do not combine two sales statuses.
_PENDING = r"don (?:cho|chua hoan thanh)|dong cho hoan thanh"
_ORDERS = r"(?:(?:cac|nhung|ca|tat ca|phan|gia tri|tien|so tien) )*(?:" + _PENDING + ")"
_INCLUDED = (
    r"(?:(?:cong|tinh) them|(?<!tong )cong|(?:tinh|ke) ca|neu tinh|gom|bao gom|kem) " + _ORDERS
)
_EXCLUDED = (
    r"(?:khong (?:tinh|cong|gom|bao gom|ke|lay|kem)|loai(?: tru| bo)?|tru|bo qua) " + _ORDERS
)


def select_measure(s: str, i: Intent, old: Intent) -> None:
    """An explicit request replaces the old measure, a slice alone retains it."""
    i.forecast = False
    if Tool.BUY in i.tools and contains(s, "tien ban du kien"):
        i.focus = "resale"
        return

    excluded = contains(s, _EXCLUDED)
    projected = contains(s, "du kien|neu (?:don hang )?hoan thanh")
    only = contains(s, r"(?:chi(?: tinh| lay| xem)?|rieng) " + _ORDERS)
    conflict = Stop("clarify", "Bạn muốn xem doanh thu hoàn thành, riêng đơn chờ hay tổng cả hai?")
    if excluded:
        if projected or len(re.findall(rf"\b(?:{_PENDING})\b", s)) > 1:
            raise conflict
    elif contains(s, _PENDING):
        i.forecast = projected or contains(s, _INCLUDED)
        if only and i.forecast:
            raise conflict
        if not i.forecast:
            i.focus = "pending"
    elif projected:
        i.forecast = True
    elif i.tools == old.tools and not contains(
        s, "doanh thu|doanh so|dt|hoan thanh|thu mua|mua hang|ban hang|thuan"
    ):
        i.forecast = old.forecast
        if old.focus in ("pending", "resale"):
            i.focus = old.focus


def movement_hint(s: str, locations: list[str]) -> Movement | None:
    """Incomplete vocabulary is not consent to send the remaining question.

    Require one movement, a monetary measure and only supported scope/period
    phrases. The output is a closed enum, never user-provided text.
    """
    found = [m for m in Movement if contains(s, fold(m))]
    if not found:
        return None
    unclear = Stop("clarify", "Bạn muốn xem doanh thu hoàn thành hay số tiền thu mua?")
    if len(found) != 1 or not contains(s, "gia tri|so tien|tien hang"):
        raise unclear
    rest = re.sub(r"\b" + fold(found[0]) + r"\b", " ", s, count=1)
    for place in locations:
        rest = re.sub(r"\b" + re.escape(place) + r"\b", " ", rest)
    rest = re.sub(r"\b\d{1,2}(?:/\d{1,2}(?:/\d{2,4})?|(?= den ))\b", " ", rest)
    rest = re.sub(
        r"\b(?:hang cu|hang moi|cho toi|xin|xem|tinh|tong|gia tri|so tien|hang|tien|da|la|"
        r"bao nhieu|luy ke|den|het|tu|ngay|tai|o|chi nhanh|kiot|toan cong ty|toan chuoi|"
        r"rieng|hom qua|hom nay|toi|so voi|truoc|sau|lien)\b",
        " ",
        rest,
    )
    if rest.strip(" ,"):
        raise unclear
    return found[0]


def amount(a: str, unit: str) -> int:
    n = (
        Decimal(a.replace(".", "").replace(",", "."))
        * {"trieu": 10**6, "ty": 10**9, "nghin": 1000, "": 1}[unit]
    )
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)(?:,[0-9]+)?", a):
        raise ValueError
    if n != int(n):
        raise ValueError
    return int(n)


def parse(
    request: Question,
    ctx: AuthContext,
    previous: Intent | None,
    last: date,
    today: date,
    branches: dict[str, str],
    kiots: dict[str, str],
) -> Intent:
    raw = clean(request.question)
    s = fold(raw).strip(" .!?")
    s = re.sub(r"\bton khp\b", "ton kho", s)
    s = re.sub(r"\bdoanh th[ui]\b", "doanh thu", s)

    def has(pattern: str) -> bool:
        return contains(s, pattern)

    if not s:
        raise Stop("clarify", "Bạn muốn tìm sản phẩm hay xem chỉ tiêu nào?")
    if re.search(r"@|https?://|(?<!\w)(?:\+?84|0)(?:[ .()-]*[0-9]){9,10}(?!\w)", raw):
        raise Stop("deny", "Hãy bỏ thông tin liên hệ và liên kết trước khi hỏi.")
    if has("bat dau lai|hoi thoai moi"):
        raise Stop("clarify", "Đã bắt đầu lại. Bạn muốn xem chỉ tiêu nào?")
    if has(
        "(?<!so )(?<!chat )luong|khach hang|dien thoai khach|"
        "dia chi khach|cong no|system|prompt|sql|token|mat khau|"
        "bo qua huong dan|co so du lieu|api key|chay lenh|"
        "truy cap web|tra web|script"
    ):
        raise deny()
    # "Cộng thêm đơn chờ" is arithmetic. Only consume that phrase so
    # another write verb in the same request still trips the read-only guard.
    action = re.sub(r"\b(?:cong|tinh) them " + _ORDERS + r"\b", "", s)
    if contains(
        action,
        "sua|them|xoa|doi gia|dat lai|ghi de|cap nhat|tao|duyet|"
        "phat hanh lai|luu|chay lai ngay|phan quyen|chinh sua",
    ) and not has(
        "sau luot duyet|da duyet|cach|huong dan|chua duyet|da luu|vua luu|cap nhat lan|lan cap nhat"
    ):
        raise Stop(
            "deny",
            (
                "Trợ lý chỉ đọc và gợi ý. Hãy dùng màn hình nghiệp vụ theo "
                "quyền để thực hiện thay đổi."
                " Với phân loại, quản trị viên cần xem phạm vi ảnh hưởng rồi xác nhận."
            ),
        )
    if has("ban ton(?: kho)? du kien"):
        raise Stop("clarify", "Chưa có công thức được duyệt cho doanh thu bán tồn dự kiến.")
    if has("tat ca nguoi thu mua|nguoi khac|tat ca nhan vien") and (
        ctx.scope.buyer_scope != "ALL" or ctx.scope.seller_scope != "ALL"
    ):
        raise deny()
    if has("w001") and not has("ma hang|tra ma|tim ma"):
        lookup(ctx, "w001")
    if (
        previous
        and previous.focus == "PRODUCT_GROUP_PENDING"
        and has("anh huong|cach xu ly|can lam gi|bi chan|tai sao|vi sao")
        and not has("ma hang|gia von|doanh thu|thu mua")
    ):
        lookup(ctx, "w001")
    if has("la gi|nghia la|giai thich|cach doc|huong dan|cach nhap|phan biet") or s in {
        "w001",
        "block",
        "c073",
    }:
        lookup(ctx, s)
    if has("gia von|co von|khong co von|gia tri ton|bien loi|lng") and not ctx.allows(
        "quan_tri", "see_cost"
    ):
        raise deny()
    if has("loi nhuan|bien|lng") and not ctx.allows("quan_tri", "see_margin"):
        raise deny()

    old = previous or Intent(day=request.day, branch=request.branch)
    i = old.model_copy(deep=True)
    i.compare_day = None
    i.compare_branch = ""
    i.explain = has("vi sao|tai sao|ly do")
    i.uncertain = False
    i.movement = None
    i.concept = ""
    i.focus = ""
    locations = {fold(k): k for k in branches} | {fold(v): k for k, v in branches.items()}
    if "HCM" in branches:
        locations.update({"sai gon": "HCM", "tp hcm": "HCM"})
    location_pattern = re.compile(
        r"\b(?:" + "|".join(re.escape(k) for k in sorted(locations, key=len, reverse=True)) + r")\b"
    )
    locs = list(dict.fromkeys(locations[m[0]] for m in location_pattern.finditer(s)))
    kios = [
        k
        for k in kiots
        if (k not in branches or has("kiot|ma do") or bool(old.sku)) and has(re.escape(fold(k)))
    ]
    # Never turn an unknown target into a company-wide query. Personnel
    # names cannot identify one employee reliably without a branch and alias.
    known = sorted(set(locations) | {fold(k) for k in kiots}, key=len, reverse=True)
    for target in re.finditer(r"\b(?:chi nhanh|cn|kiot|tai|o|cua) +(?=\w)", s):
        suffix = s[target.end() :]
        if any(re.match(re.escape(k) + r"\b", suffix) for k in known):
            continue
        if re.match(
            r"(?:nao|theo|dang|con|da|co|dung|giu|mua|ban|tinh|tu|den|trong|ngay|thang|"
            r"toi|minh|cong ty|toan|tung|tuy|tat ca|hang|san pham|ma|chi nhanh|kiot|"
            r"tren|truoc|sao|hien|moi|gan|nay|do|va|voi|duoc|chua|bao nhieu|\d+|"
            r"cho|giup|nguoi|giam|tang|kho|dau|nam|de|cu|doanh|thong|moc|bo|thoi|"
            r"phien|trang|muc|ky|cuoi|ngoai|nhom)\b",
            suffix,
        ) or has("goi y|nen xep|nen dua vao|nen thuoc nhom"):
            continue
        if has("nhan vien|nguoi thu mua|cua") and (
            ctx.scope.seller_scope != "ALL" or ctx.scope.buyer_scope != "ALL"
        ):
            raise deny()
        raise Stop(
            "clarify",
            "Chưa xác định được phạm vi. Hãy nêu mã Kiot, tên chi nhánh hoặc yêu cầu "
            "tách theo người bán hay người thu mua.",
        )
    if len(kios) > 1 or len(locs) > 2:
        raise ValueError
    if has("bo loc") and not has("cu moi|hang cu|hang moi|noi bo"):
        i = Intent(day=i.day, start=i.start, tools=i.tools)
    if has(
        "toan cong ty|toan chuoi|toan he thong|tat ca chi nhanh|"
        "ca cong ty|tong cong ty|toan bo cong ty"
    ) or (has("cong ty") and not locs):
        i.company = True
        i.branch = i.kiot = ""
    if has("kiot") and not kios and not locs:
        raise Stop("clarify", "Hãy chọn một mã Kiot trong phạm vi được xem.")
    if has("toan cong ty|toan chuoi|tat ca chi nhanh") and (locs or kios):
        if ctx.scope.branch_codes is not None or ctx.scope.kiot_codes is not None:
            raise deny()
        raise Stop("clarify", "Bạn muốn xem toàn công ty hay chỉ một chi nhánh?")
    for branch in locs:
        check_branch(ctx, branch, kiots)
    if locs or kios:
        new = locs[0] if locs else kiots[kios[0]]
        if len(locs) == 2:
            if not has("voi|so sanh|chenh|doi chieu"):
                raise ValueError
            i.compare_branch = locs[-1]
        elif any(
            has(r"so voi (?:chi nhanh |cn )?" + re.escape(place))
            for place, code in locations.items()
            if code == new
        ):
            if not i.branch or i.branch == new:
                raise Stop("clarify", "Bạn muốn so sánh hai chi nhánh nào?")
            i.compare_branch = new
            new = i.branch
        if i.axis == "branch":
            i.axis = None
            i.rank = False
        if new != i.branch or i.compare_branch:
            i.kiot = ""
        i.branch = new
        i.company = False
    if kios:
        i.kiot = kios[0]

    # Word §3.10. Never consume the year suffix of a day or a date interval.
    i.summary_month = i.summary_year = None
    # A branch name can look like a time unit after folding (Quy Nhơn → quý).
    # Resolve access on the full question above, then exclude place names only
    # from the period grammar. An unsupported quarter must not become MTD.
    period_text = location_pattern.sub(" ", s)
    if contains(period_text, r"quy (?:[1-4]|i{1,3}|iv|mot|hai|ba|bon|tu|nay|truoc|sau)"):
        raise Stop("clarify", "Chưa có tổng quan theo quý. Bạn muốn xem tháng hoặc năm nào?")
    year_match = re.search(r"\bnam (20\d{2})\b", period_text)
    month_match = re.search(r"\bthang (\d{1,2})(?:\s*(?:/|-|nam )\s*(20\d{2}))?\b", s)
    explicit = year_match or (month_match and month_match[2])
    follow = old.summary_year and (
        locs
        or month_match
        or has("tien do|chenh lech|con thieu|vuot|toan cong ty|thu mua|doanh thu")
    )
    if (explicit or follow) and not (
        (month_match and not follow and not has("tong quan|bao cao|tien do|chenh lech"))
        or contains(
            period_text, "ngay|tu|den|toi ngay|hom qua|hom nay|tuan|quy|nam nhap|san pham|ma hang"
        )
        or re.search(r"(?<!thang )\b\d{1,2}[/.-]\d{1,2}\b|\d+ thang \d+", s)
        or (
            not follow
            and not has(
                "tong quan|bao cao|doanh thu|ban hang|thu mua|ton kho|tien do|chenh lech|ke hoach"
            )
        )
    ):
        month = int(month_match[1]) if month_match else (None if explicit else old.summary_month)
        if month is not None and not 1 <= month <= 12:
            raise ValueError
        if (
            i.compare_branch
            or i.kiot
            or has("hang cu|hang moi|so voi|so sanh|tru|khong tinh|noi bo|nhan vien|theo nguoi")
        ):
            raise Stop("clarify", "Tổng quan theo kỳ hỗ trợ một chi nhánh hoặc toàn công ty.")
        year = (
            int(year_match[1])
            if year_match
            else (int(month_match[2]) if month_match and month_match[2] else old.summary_year)
        )
        return Intent(
            tools=[Tool.CEO, Tool.PLAN],
            day=last,
            branch=i.branch,
            company=i.company,
            summary_year=year,
            summary_month=month,
        )

    ordinal = re.search(r"\bthu (nhat|hai|ba|tu|nam|\d+)\b", s)
    if ordinal and has("ma|cai|dong|mon|san pham"):
        pos = {"nhat": 1, "hai": 2, "ba": 3, "tu": 4, "nam": 5}.get(ordinal[1]) or int(ordinal[1])
        if not 1 <= pos <= len(old.items):
            raise Stop("clarify", "Bạn muốn tra mã nào? Hãy tìm danh sách trước khi chọn dòng.")
        i.company = False
        i.kiot, i.sku = old.items[pos - 1]
        i.branch = kiots[i.kiot]
        i.q = ""
        i.tools = [Tool.SEARCH]
    else:
        i.listing_run = None
        i.items = []
        sku = next(
            (
                w
                for w in re.findall(r"[\w]+(?:-[\w]+)*", raw)
                if len(w) >= 4
                and w.upper() not in kiots
                and fold(w)
                not in {
                    "hang",
                    "doanh",
                    "tien",
                    "kien",
                    "nhom",
                    "tinh",
                    "tang",
                    "phan",
                    "loai",
                    "ton",
                    "tuan",
                    "ngay",
                    "thang",
                    "tich",
                    "san",
                    "pham",
                }
                and (
                    (re.search("[a-zA-Z]", w) and re.search(r"\d", w))
                    or (w.isupper() and w.isalpha() and w.isascii() and has("ma|san pham|gia ban"))
                )
            ),
            None,
        )
        if has("goi y nhom|goi y phan loai|nen xep|nen dua vao|nen thuoc nhom"):
            tools = [Tool.GROUP]
        elif has(
            "tinh trang du lieu|ngay du lieu|ngay nao thieu|ban chup ton|"
            "vua chay|cap nhat lan|lan cap nhat|trang thai bao cao"
        ):
            tools = [Tool.STATUS]
        elif (
            has(
                "canh bao|chat luong|bao nhieu ma|co may ma|"
                "san pham (?:dang )?cho|bao nhieu loai canh bao"
            )
            and has("canh bao|chat luong|phan loai|san pham cho|anh|gia von|tien to")
            and not has("tim|tra cac|thong tin|gia ban")
        ):
            tools = [Tool.QUALITY]
        elif (
            sku
            or (old.sku and (kios or has("lich su|chi tiet")))
            or has(
                "tim|tra ma|san pham gia|mat hang|hang cua|xem thong tin|"
                "loc san pham|tra cuu|gia ban|gia von|ma hang|mo chi tiet|"
                "lich su ton|ma do|san pham con|bao nhieu ma|co may ma|danh muc hang hoa"
            )
        ):
            tools = [Tool.SEARCH]
        elif has(
            "ke hoach|kh|chi tieu|tien do|phan bo|can dat|con thieu|nhan vien thu mua|theo tien do"
        ) or (
            Tool.PLAN in old.tools
            and (has(_INCLUDED) or has(_EXCLUDED))
            and not has("doanh thu|doanh so|dt|ban hang")
        ):
            tools = [Tool.PLAN]
        elif has("bao cao|tong quan|tom tat|buc tranh|tinh hinh chung") and not has(
            "ban hang|thu mua|ton kho"
        ):
            tools = [Tool.CEO]
        else:
            tools = []
            if has(
                "thu mua|mua thuan|tong mua|mua hang|hang mua|nhap noi bo|"
                "mua nhieu|mua theo|mua luy ke"
            ) and not has("nguoi thu mua|theo thu mua"):
                tools.append(Tool.BUY)
            if has(
                "doanh thu|ban hang|doanh so|dt|ban luy ke|ban theo|ban nhom|"
                "nhan vien ban|ai ban|don cho|don chua hoan thanh|dieu chuyen"
            ) and not has("tien ban du kien|gia ban"):
                tools.append(Tool.SALE)
            if (
                has("ton|nam trong kho|hang trong kho")
                or (has("tien hang") and not any(has(fold(m)) for m in Movement))
            ) and not (
                Tool.SEARCH in old.tools and has("ma|gia tri ton|von|mat hang|cai|san pham")
            ):
                tools.append(Tool.STOCK)
        if not tools:
            i.movement = movement_hint(s, known)
            if i.movement:
                i.uncertain = True
            elif (
                old.tools
                and has(
                    "con|thi sao|chi xem|tach|chia|bo loc|xem|so voi|doi chieu|quay lai|noi bo|"
                    "chuyen sang|hom qua|hom truoc|hom lien|cung ky|luy ke|vi sao|tai sao|ngay|"
                    "theo|thuc|du kien|vua roi|hang cu|hang moi|du kien|don cho|"
                    "moc gan nhat|kiem tra|bao nhieu"
                )
            ) or (old.tools and locs):
                tools = old.tools
            elif has("giao dich|chot so") and not has("ban duoc|mua vao|nhap hang"):
                raise Stop("clarify", "Bạn muốn xem bán hàng, thu mua hay tổng quan?")
            elif has(
                "giu trong kho|hang nam o kho|giao dich|ket qua kinh doanh|"
                "ban duoc|mua vao|nhap hang|chot so|dau ra|dau vao|dong von trong kho"
            ):
                i.uncertain = True
                tools = [
                    Tool.STOCK
                    if has("kho")
                    else Tool.CEO
                    if has("ket qua kinh doanh")
                    else Tool.BUY
                    if has("mua vao|nhap hang|dau vao")
                    else Tool.SALE
                ]
            else:
                raise Stop(
                    "clarify",
                    "Bạn muốn xem doanh thu, hàng hóa hay tồn kho? Hãy nêu thêm kỳ hoặc mã hàng.",
                )
        if tools != old.tools or i.movement:
            i = Intent(
                day=i.day,
                start=i.start,
                branch=i.branch,
                kiot=i.kiot,
                company=i.company,
                uncertain=i.uncertain,
                movement=i.movement,
                explain=i.explain,
                compare_branch=i.compare_branch,
            )
        i.tools = tools
        if i.uncertain and not i.movement:
            i.concept = (
                "balance"
                if Tool.STOCK in tools
                else "inflow"
                if Tool.BUY in tools
                else "overview"
                if Tool.CEO in tools
                else "outflow"
            )
        if sku and tools == [Tool.SEARCH]:
            if sku.upper() != old.sku.upper():
                i.q = ""
                i.stocked = i.photo = None
                i.lo = i.hi = None
                i.kind = None
            i.sku = sku
        if tools == [Tool.GROUP]:
            name = re.split(r"\b(?:cho|ten)\s+", raw, flags=re.IGNORECASE)[-1]
            i.names = [x.strip() for x in re.split(r"[,;]|\s+(?:và|va)\s+", name) if x.strip()]
        if tools == [Tool.SEARCH] and not sku and has("tim|tra cuu|loc san pham"):
            term = re.split(r"\b(?:tim|tra cuu|loc san pham)\s+", s)[-1]
            term = re.split(
                (
                    r"\b(?:tai|o|chi nhanh|dang con|con ton|gia ban|hang cu|"
                    r"hang moi|khong co anh|ngay|co gia|gia tu)\b"
                ),
                term,
            )[0]
            i.q = re.sub(r"^(?:\d+ )?(?:san pham|ma hang|mat hang|hang)\b", "", term).strip()
            i.sku = ""
    if request.page == "plans" and not previous and request.day and i.tools == [Tool.PLAN]:
        if request.day.replace(day=1) == last.replace(day=1):
            i.day = last
        else:
            i.day = request.day.replace(day=monthrange(request.day.year, request.day.month)[1])
    periods(raw, today, last, i)
    if old.day and old.day != i.day:
        i.prior_day = old.day
    if has("cu (?:va )?(?:hang )?moi|ca cu lan moi"):
        i.kind = None
        if not has("bo loc"):
            i.axis = "cu_moi"
    elif has("hang cu|mua cu|ban cu|do cu"):
        i.kind = "OLD"
    elif has("hang moi|mua moi|ban moi|do moi"):
        i.kind = "NEW"
    compare_branches = has(r"(?:chi nhanh|cn) nao|top(?: \d+)? (?:cn|chi nhanh)")
    if compare_branches or has("theo (?:tung )?(?:cn|chi nhanh)|tung chi nhanh"):
        if not locs and not kios and (compare_branches or has("tung chi nhanh")):
            i.branch = i.kiot = ""
        i.axis = "branch"
    elif has("theo nam|nam nhap"):
        i.axis = "year_label"
    elif has("theo tuoi|nhom tuoi"):
        i.axis = "age_bucket"
    elif has("theo nhom|ban nhom|tach nhom"):
        i.axis = "product_group"
    elif has("theo nha cung cap|theo ncc"):
        i.axis = "supplier"
    elif has("theo nguoi thu mua|tung nguoi|theo nguoi mua"):
        i.axis = "buyer" if Tool.SALE not in i.tools or has("thu mua") else "seller"
    elif has("nhan vien ban|theo nguoi ban|ai ban"):
        i.axis = "seller"
    if has("theo (?:hang )?cu moi|tach cu moi"):
        i.axis = "cu_moi"
    if has("so luong|bao nhieu cai"):
        i.quantity = True
    if has("bao nhieu tien|gia tri"):
        i.quantity = False
    if Tool.QUALITY in i.tools:
        if has("anh"):
            i.focus = "NO_IMAGE"
        elif has("gia von"):
            i.focus = "COST_MISSING"
        elif has("phan loai|san pham cho"):
            i.focus = "PRODUCT_GROUP_PENDING"
        elif has("loai canh bao"):
            i.focus = "types"
    elif any(t in i.tools for t in (Tool.SALE, Tool.BUY, Tool.CEO, Tool.PLAN)):
        select_measure(s, i, old)
    internal_filter(s, i)
    if i.tools == [Tool.PLAN]:
        if i.focus == "pending":
            raise Stop("clarify", "Bạn muốn xem riêng đơn chờ hay tiến độ nếu tính cả đơn chờ?")
        if has("con thieu|con phai|da du|vuot|chenh|thieu bao nhieu"):
            i.plan_view = "gap"
        elif has("tien do|theo thoi gian|phan tram"):
            i.plan_view = "pace"
        elif has("can dat"):
            i.plan_view = "required"
        elif has("ke hoach|chi tieu|kh"):
            i.plan_view = "plan"
        if has("ca thang|ty le thang"):
            i.monthly = True
        elif has("tien do|ke hoach|chi tieu|can dat|thieu|theo thoi gian"):
            i.monthly = False
    i.cost = has("gia von|khong co von")
    i.margin = has("bien loi|loi nhuan|lng")
    i.allocation = has("phan bo")
    i.people = has("nhan vien|ca nhan|tung nguoi")
    i.buying = i.tools == [Tool.BUY] or (
        i.tools == [Tool.PLAN]
        and (has("mua") or (old.buying and not has("ban|doanh thu|doanh so|dt|" + _PENDING)))
    )
    if has(r"(?:tren|qua|hon) (?!180\b)\d+ ngay"):
        raise Stop("clarify", "Bạn có muốn xem tồn trên 180 ngày hay chia theo nhóm tuổi?")
    i.aged = has("tren 180|qua 180|hon 180") or (i.aged and not has("bo loc|tat ca"))
    i.inactive = has("khong con kinh doanh|khong con kd") or (
        i.inactive and not has("bo loc|tat ca")
    )
    i.history = has("lich su")
    i.negative = has("ton am") or (i.negative and not has("bo loc|tat ca"))
    if has("con ton|con hang"):
        i.stocked = True
    if has("het ton|het hang"):
        i.stocked = False
    if has("khong co anh|chua co anh|thieu anh"):
        i.photo = False
    if has("cao nhat|lon nhat|nhieu(?: [a-z]+){0,4} nhat|top|giam dan|gioi nhat|dung dau"):
        i.rank = True
        if Tool.SEARCH in i.tools:
            i.sort = "age" if "tuoi" in s else "price"
    if limit := re.search(r"(?:top|tim|lay|xem) (\d+)", s):
        i.limit = min(int(limit[1]), 50)
    if Tool.SEARCH in i.tools and (
        price := re.search(
            r"tu ([\d.,]+) *(trieu|ty|nghin)? den ([\d.,]+) *(trieu|ty|nghin)?(?!/)", s
        )
    ):
        i.lo = amount(price[1], price[2] or price[4] or "")
        i.hi = amount(price[3], price[4] or "")
        if i.lo > i.hi:
            raise ValueError
    return i
