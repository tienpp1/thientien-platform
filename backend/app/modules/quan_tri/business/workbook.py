"""Mẫu §10. Chỉ đọc giá trị, không thực thi nội dung của tệp tải lên."""

import re
from base64 import b64decode
from datetime import date
from io import BytesIO
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from app.core.errors import ApiError

from .changes import invalid

type Key = tuple[str, str, str, str]
HEAD = ("Chi nhánh", "Cấp", "Chỉ tiêu", "Nhân viên", "Kế hoạch (đồng)")
LABELS = {
    "BRANCH": "Chi nhánh",
    "SELLER": "Nhân viên bán",
    "BUYER": "Người thu mua",
    "SALE_OLD": "Bán hàng cũ",
    "SALE_NEW": "Bán hàng mới",
    "BUY_OLD": "Thu mua cũ",
    "BUY_NEW": "Thu mua mới",
    "SALE": "Bán hàng",
    "BUY": "Thu mua cá nhân",
}


def template(
    month: date, revision: str, rows: list[tuple[Key, str | None]], *, demo: bool = False
) -> bytes:
    book = Workbook()
    ws = book.worksheets[0]
    ws.title = "Kế hoạch · DỮ LIỆU GIẢ LẬP" if demo else "Kế hoạch"
    if demo and ws.oddHeader is not None:
        ws.oddHeader.center.text = "DỮ LIỆU GIẢ LẬP"
    ws.append([month.isoformat(), revision])
    ws.row_dimensions[1].hidden = True
    ws.append(HEAD)
    ws.freeze_panes = "E3"
    for i, width in enumerate([18, 22, 25, 36, 28], 1):
        ws.column_dimensions[get_column_letter(i)].width = width
        cell = ws.cell(2, i)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="155449")
    ws["E2"].comment = Comment(
        "Chỉ sửa cột E. Nhập số nguyên đồng. Từ 16 đến 18 chữ số phải giữ dạng văn bản. "
        "Ô trống gỡ chỉ tiêu. Chỉ gồm các dòng được phép sửa.",
        "Thiên Tiến",
    )
    for (branch, level, segment, name), value in rows:
        ws.append([branch, LABELS[level], LABELS[segment], name, value])
        for cell in ws[ws.max_row]:
            cell.data_type = "s"
        ws.cell(ws.max_row, 5).number_format = "@"
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def read_rows(content: str, month: date, revision: str) -> dict[Key, str | None]:
    try:
        stream = BytesIO(b64decode(content, validate=True))
        with ZipFile(stream) as archive:
            files = archive.infolist()
            if len(files) > 100 or sum(f.file_size for f in files) > 8_000_000:
                raise invalid("Tệp Excel quá lớn.")
            for f in files:
                if f.filename.endswith(".bin") or b"<!DOCTYPE" in archive.read(f).upper():
                    raise invalid("Mẫu không hỗ trợ macro hoặc liên kết mở rộng.")
        book = load_workbook(stream, read_only=True, keep_links=False)
        ws = book.worksheets[0]
        if len(book.sheetnames) != 1 or (ws.max_row or 0) > 5002 or ws.max_column != 5:
            raise invalid("Tệp không đúng mẫu kế hoạch.")
        lines = ws.iter_rows(values_only=True)
        if next(lines)[:2] != (month.isoformat(), revision) or next(lines) != HEAD:
            raise invalid("Mẫu sai kỳ hoặc đã cũ. Hãy tải lại mẫu.")
        result: dict[Key, str | None] = {}
        for i, row in enumerate(lines, 3):
            branch, level, segment, name, raw = row
            lvl = next(k for k in ("BRANCH", "BUYER", "SELLER") if LABELS[k] == level)
            seg = next(
                k for k in LABELS if LABELS[k] == segment and (k == "BUY") == (lvl == "BUYER")
            )
            key = (str(branch), lvl, seg, str(name or ""))
            if key in result:
                raise invalid(f"Dòng {i} bị trùng.")
            value = None
            if raw is not None:
                if type(raw) not in (int, str):
                    raise invalid(f"Ô E{i} cần số nguyên đồng hoặc văn bản.")
                if isinstance(raw, int) and raw >= 10**15:
                    raise invalid(f"Ô E{i} vượt độ chính xác Excel. Hãy nhập dạng văn bản.")
                amount = str(raw).strip()
                if not re.fullmatch(r"[0-9]{1,18}|[0-9]{1,3}(?:\.[0-9]{3}){1,5}", amount):
                    raise invalid(f"Ô E{i} cần số nguyên đồng, tối đa 18 chữ số.")
                value = str(int(amount.replace(".", "")))
            result[key] = value
        book.close()
        return result
    except ApiError:
        raise
    except Exception as exc:
        raise invalid("Không đọc được tệp. Hãy dùng đúng mẫu .xlsx.") from exc
