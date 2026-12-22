"""Word 2.7. Two-page annual document. Keep VND in Excel and round only for PDF."""

from decimal import ROUND_HALF_UP, Decimal
from importlib.resources import files
from io import BytesIO

from fastapi import APIRouter, Request, Response
from fpdf import FPDF
from openpyxl import Workbook
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.errors import ApiError
from app.platform.audit.log import audit
from app.platform.auth.dependencies import DB, Current

from ..business.changes import xlsx
from ..pipeline import tables as t
from ..reports.models import display
from .annual import CODES, Month, Plan
from .router import access, check_selection

router = APIRouter(prefix="/api/executive")


def billions(value: int) -> str:
    return str((Decimal(value) / 10**9).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)).replace(
        ".", ","
    )


def amounts(plan: Plan, b: str, m: int) -> tuple[int, int, int, str]:
    a, c, d, e = plan.totals(b, m)
    s, p = a + c, d + e
    return s, p, s - p, display(Decimal(s - p) / s if s else None, "ratio")


def annual_pdf(
    plan: Plan, year: int, label: str, names: dict[str, str], covered: set[int]
) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(False)
    for style, name in (("", "Regular"), ("B", "Bold")):
        pdf.add_font(
            "Roboto", style, str(files("font_roboto").joinpath(f"files/Roboto-{name}.ttf"))
        )

    def cell(
        x: float,
        y: float,
        w: float,
        text: str,
        size: float = 8,
        bold: bool = False,
        fill: str = "",
        left: bool = False,
    ) -> None:
        pdf.set_xy(x, y)
        pdf.set_text_color("#163354")
        if fill:
            pdf.set_fill_color(fill)
        pdf.set_font("Roboto", "B" if bold else "", size)
        while pdf.get_string_width(text) > w - 1 and size > 4:
            size -= 0.5
            pdf.set_font("Roboto", "B" if bold else "", size)
        pdf.c_margin = 0.4
        pdf.cell(w, 6, text, align="L" if left else "C", fill=bool(fill))

    def header() -> None:
        pdf.add_page()
        cell(9, 8, 191, f"THIÊN TIẾN   /   Kế hoạch năm {year}", 16, True, left=True)
        cell(9, 16, 191, label, 10, True, left=True)
        cell(
            9,
            24,
            191,
            "DỮ LIỆU GIẢ LẬP    ·    Tỷ đồng    /    Làm tròn đến triệu đồng",
            8,
            left=True,
        )
        cell(9, 284, 191, f"Thiên Tiến   /   Kế hoạch kinh doanh     ·     {pdf.page_no()} / 2", 8)

    header()
    sold, bought, margin, rate = amounts(plan, "", 0)
    for i, (key, value) in enumerate(
        [("Doanh thu", sold), ("Thu mua", bought), ("LNG  ·  " + rate, margin)]
    ):
        x = 9 + i * 65
        cell(x, 37, 61, key, 10, True, "#DFECF8")
        cell(x, 43, 61, billions(value), 13, True, "#DFECF8")

    def summary(y: int) -> None:
        for i, name in enumerate(["Chi nhánh", "Bán", "Mua", "LNG", "% LNG", "% Bán"]):
            cell(9 + i * 32, y, 32, name, 9, True, "#C5DDF1")
        for j, b in enumerate([*CODES, ""]):
            s, p, profit, r = amounts(plan, b, 0)
            for i, name in enumerate(
                [
                    names.get(b, "Tổng cộng"),
                    billions(s),
                    billions(p),
                    billions(profit),
                    r,
                    display(Decimal(s) / sold if sold else None, "ratio"),
                ]
            ):
                cell(
                    9 + i * 32,
                    y + 6 + j * 6,
                    32,
                    name,
                    9,
                    not b,
                    "#E0F4EF" if not b else "#F1F6FA" if j % 2 else "",
                )

    summary(59)

    def matrix(y: int, b: str, detail: bool) -> None:
        labels = ["Bán", "Mua", "LNG", "% LNG"]
        if detail:
            labels = ["Bán cũ", "Bán mới", "Mua cũ", "Mua mới", "LNG", "% LNG"]
        for j, text in enumerate(["Tháng", *labels]):
            cell(9, y + j * 6, 23, text, 7, True, "#DFECF8")
        for i, m in enumerate([*range(1, 13), 0]):
            s, p, profit, r = amounts(plan, b, m)
            values = plan.totals(b, m) if detail else [s, p]
            for j, text in enumerate(
                [str(m) if m else "Tổng cộng", *map(billions, values), billions(profit), r]
            ):
                cell(
                    32 + i * 13,
                    y + j * 6,
                    13,
                    "—" if j and m and m not in covered else text,
                    7,
                    not j or not m,
                    "#DFECF8" if not j or not m else "#F4F8FB" if j % 2 else "",
                )

    cell(9, 107, 170, "Kế hoạch theo tháng", 12, True, left=True)
    pdf.set_draw_color("#D6E5F1")
    pdf.rect(8, 118, 194, 130, round_corners=True)
    peak = max([1] + [v for m in range(1, 13) for v in amounts(plan, "", m)[:2]])
    for j in range(5):
        pdf.line(32, 212 - j * 20, 188, 212 - j * 20)
    for m in range(1, 13):
        x = 32 + (m - 1) * 13
        pdf.line(x + 6.5, 125, x + 6.5, 212)
        for k, n in enumerate(amounts(plan, "", m)[:2]):
            height = n * 80 / peak
            pdf.set_fill_color("#2360B6" if not k else "#008577")
            pdf.rect(x + 2 + k * 5, 212 - height, 4, height, "F")
    for k, name in enumerate(("Bán", "Mua")):
        pdf.set_fill_color("#2360B6" if not k else "#008577")
        pdf.rect(11, 151 + k * 9, 3, 3, "F")
        cell(15, 149 + k * 9, 15, name)
    matrix(212, "", False)
    cell(9, 255, 191, "LNG kế hoạch = Bán - Mua. Tỷ lệ được tính trên số tiền gốc.", 9, left=True)
    header()
    for j, b in enumerate(["", *CODES]):
        cell(9, 32 + j * 50, 192, names.get(b, "Toàn công ty"), 9, True, "#DDF2EE", True)
        matrix(38 + j * 50, b, True)
    return bytes(pdf.output())


def annual_excel(plan: Plan, label: str, names: dict[str, str], covered: set[int]) -> bytes:
    book = Workbook()
    ws = book.active
    assert ws
    ws.title = "Kế hoạch"
    ws.append(["DỮ LIỆU GIẢ LẬP", label, "VND"])
    ws.append(
        [
            "Chi nhánh",
            "Tháng",
            "Bán cũ",
            "Bán mới",
            "Mua cũ",
            "Mua mới",
            "Bán",
            "Mua",
            "LNG",
            "% LNG",
        ]
    )
    for b in [*CODES, ""]:
        for m in [*range(1, 13), 0]:
            s, p, profit, _ = amounts(plan, b, m)
            if m and m not in covered:
                ws.append([names.get(b, "Toàn công ty"), m])
                continue
            ws.append(
                [
                    names.get(b, "Toàn công ty"),
                    m or "Cả năm",
                    *plan.totals(b, m),
                    s,
                    p,
                    profit,
                    Decimal(profit) / s if s else None,
                ]
            )
            ws.cell(ws.max_row, 10).number_format = "0.00%"
            for k in range(3, 10):
                ws.cell(ws.max_row, k).number_format = "#,##0"
    ws.freeze_panes = "C3"
    for col in "ABCDEFGHIJ":
        ws.column_dimensions[col].width = 24
    stream = BytesIO()
    book.save(stream)
    return stream.getvalue()


class Output(BaseModel):
    edition: int | None
    year: int = Field(ge=1900, le=9999)
    months: list[Month] = Field(default_factory=list, max_length=12)
    draft: Plan | None
    pdf: bool


@router.post("/export")
def export(data: Output, db: DB, ctx: Current, request: Request) -> Response:
    names = access(db, ctx, request, data.draft is not None)
    if not ctx.allows("quan_tri", "export_data") or request.app.state.config.app_mode != "demo":
        raise ApiError(403, "EXPORT", "Không có quyền xuất kế hoạch mẫu.")
    plan = data.draft
    covered: set[int] = set()
    current = Plan()
    label = f"{data.year} · Bản nháp · Chưa lưu"
    if data.edition is not None or plan is None:
        r = db.execute(
            select(t.edition).where(t.edition.c.year == data.year, t.edition.c.id == data.edition)
        ).first()
        if not r:
            raise ApiError(404, "VERSION", "Không tìm thấy phiên bản.")
        current = Plan.model_validate(r.payload["plan"])
        covered.update(r.payload["covered"])
        if plan is None:
            label = f"{data.year} · V{r.number}.{r.revision} · {r.name}"
    if plan is None:
        plan = current
    else:
        check_selection(current, plan, data.year, data.months)
        covered.update(data.months)
    if len(covered) < 12:
        label += f" · Chỉ có {len(covered)}/12 tháng"
    audit(
        db, request, ctx.user_id, "annual.export", target=data.edition, object_type="plan_edition"
    )
    if data.pdf:
        return Response(
            annual_pdf(plan, data.year, label, names, covered), media_type="application/pdf"
        )
    return xlsx(annual_excel(plan, label, names, covered), "Ke-hoach-" + str(data.year))
