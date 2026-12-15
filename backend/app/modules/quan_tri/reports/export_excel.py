"""§8.3. Dữ liệu động luôn là văn bản thường, không phải công thức."""

from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.core.errors import ApiError

from .models import Report
from .presentation import COLORS, FILLS, INK, heading, notes, overview

SHEETS = {
    "summary": "Tổng quan",
    "detail": "I. Mua bán",
    "purchase": "II. Thu mua",
    "incoming": "Nhập nội bộ",
    "sales": "III. Bán hàng",
    "transfers": "Điều chuyển",
    "year": "IV. Tồn kho theo năm nhập",
    "buyer": "Tồn kho theo người thu mua",
    "group": "Tồn kho theo nhóm sản phẩm",
}


def excel(report: Report) -> bytes:
    book = Workbook()
    book.remove(book.worksheets[0])
    for table in [overview(report), *report.tables]:
        ws = book.create_sheet(SHEETS[table.key])
        ws.sheet_view.showGridLines = False
        end = len(table.columns) + 1
        ws.column_dimensions["A"].width = 48
        for n in range(2, end + 1):
            ws.column_dimensions[get_column_letter(n)].width = 23
        lines = [*heading(report), table.title]
        if table.key == "summary":
            lines += notes(report)
        if table.note:
            lines.append(table.note)
        if not table.rows and not table.note:
            lines.append("Không phát sinh.")
        for n, label in enumerate(lines, 1):
            ws.merge_cells(start_row=n, start_column=1, end_row=n, end_column=max(end, 3))
            cell = ws.cell(n, 1, label)
            cell.data_type = "s"
            cell.font = Font(name="Calibri", size=14 if n == 1 else 11, bold=n in (1, 4), color=INK)
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            ws.row_dimensions[n].height = max(29, 16 * (1 + len(label) // 85))
        if not table.rows:
            continue
        h = len(lines) + 1
        ws.freeze_panes = f"B{h + 1}"
        ws.print_title_rows = f"1:{h}"
        ws.print_title_cols = "A:A"
        ws.row_dimensions[h].height = 32
        for j, title in enumerate([table.heading, *(c.title for c in table.columns)], 1):
            cell = ws.cell(h, j, title)
            cell.data_type = "s"
            cell.fill = PatternFill("solid", fgColor=INK)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.alignment = Alignment(vertical="center", horizontal="center", wrap_text=True)
        for i, row in enumerate(table.rows, h + 1):
            ws.row_dimensions[i].height = max(23, 18 * (1 + len(row.caption or row.label) // 35))
            for j in range(1, end + 1):
                cell = ws.cell(i, j)
                cell.fill = PatternFill("solid", fgColor=FILLS[row.level])
                cell.font = Font(
                    name="Calibri",
                    bold=row.level < 3,
                    color=INK if j == 1 else COLORS[row.tones[j - 2]],
                )
                cell.alignment = Alignment(
                    horizontal="left" if j == 1 else "right",
                    vertical="center",
                    wrap_text=j == 1,
                    indent=row.level if j == 1 else 0,
                )
                if j == 1:
                    cell.value = row.caption or row.label
                    cell.data_type = "s"
                    continue
                value = row.values[j - 2]
                unit = table.columns[j - 2].unit
                if value is None:
                    if unit != "day":
                        cell.value = "—"
                elif unit == "ratio":
                    cell.value = value
                    cell.number_format = "0.##%"
                else:
                    number = int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))
                    if abs(number) >= 10**15:
                        raise ApiError(422, "EXCEL_LIMIT", "Số tiền vượt độ chính xác của Excel.")
                    cell.value = number
                    cell.number_format = '#,##0" đ"'
    stream = BytesIO()
    book.save(stream)
    return stream.getvalue()
