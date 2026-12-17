"""Đọc lại chính các tệp tải qua Playwright. Chạy sau make e2e."""

import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from openpyxl import Workbook, load_workbook
from pypdf import PdfReader

from app.modules.quan_tri.reports.models import Report

ROOT = Path(__file__).resolve().parents[2] / "data" / "m6/final" / "regression" / "exports"


def verify_allocations() -> None:
    for key in ("report", "2026-10-01", "2026-11-30", "2026-12-03", "filtered"):
        api_file = "api" if key == "report" else key
        report = Report.model_validate_json((ROOT / (api_file + ".json")).read_text())
        book = load_workbook(ROOT / (key + ".xlsx"), read_only=True)
        sheet = " ".join(str(r[0]) for r in book.worksheets[0].values)
        pdf = " ".join(PdfReader(ROOT / (key + ".pdf")).pages[0].extract_text().split())
        for text in (sheet, pdf):
            assert f"Báo cáo tháng {report.data_date:%m/%Y}" in text
            if not report.allocations:
                assert "Chưa có kế hoạch" in text and "Chênh " not in text
            for a in report.allocations:
                if not a.difference:
                    continue
                label = "Bán hàng" if a.segment == "SALE" else "Thu mua hàng cũ"
                assert (
                    f"{a.branch} · {label} · Chi nhánh {a.target:,} · Nhân viên {a.assigned:,}"
                    f" · Chênh {a.difference:,} đ"
                ).replace(",", ".") in text, (key, a.branch, a.segment)
        paper = "print" if key == "report" else key + "-print"
        pages = PdfReader(ROOT / (paper + ".pdf")).pages
        printed = " ".join(" ".join(p.extract_text() for p in pages).split())
        assert all(t.title in printed for t in report.tables)
        assert not any(v in printed for v in ("NaN", "Infinity", "undefined", "null", "§10"))
        if key == "2026-10-01":
            assert "Chưa có kế hoạch" in printed and "Cần đạt 3,23%" not in printed
        elif key == "2026-12-03":
            assert "Thiếu bản chụp tồn" in printed and "31.584.099" in printed
            assert all(r.values[0] is None for r in report.tables[5].rows)
            assert all(
                row[1] is None
                for row in list(book.worksheets[6].values)[-len(report.tables[5].rows) :]
            )
        elif key == "filtered":
            assert "Tổng công ty" not in printed and "Hà Nội" not in printed
        print(key, len(report.allocations), "allocations PASS", len(pages), "print pages")


def verify_cells(api: Report, book: Workbook) -> None:
    assert len(book.worksheets) == len(api.tables) + 1
    for sheet, table in zip(book.worksheets[1:], api.tables, strict=True):
        if not table.rows:
            continue
        cells = list(sheet.values)[-len(table.rows) :]
        for result, line in zip(cells, table.rows, strict=True):
            assert result[0] == (line.caption or line.label)
            assert all(x is None for x in result[1 + len(table.columns) :])
            for value, col, x in zip(
                line.values, table.columns, result[1 : 1 + len(table.columns)], strict=True
            ):
                if value is None:
                    assert x == ("—" if col.unit != "day" else None)
                elif col.unit == "ratio":
                    assert Decimal(str(x)).quantize(
                        Decimal(".0001"), rounding=ROUND_HALF_UP
                    ) == value.quantize(Decimal(".0001"), rounding=ROUND_HALF_UP)
                else:
                    assert isinstance(x, int) and x == value.quantize(
                        Decimal(1), rounding=ROUND_HALF_UP
                    )


def verify() -> None:
    verify_allocations()
    api = Report.model_validate_json((ROOT / "api.json").read_text())
    grid = json.loads((ROOT / "ui.json").read_text())
    book = load_workbook(ROOT / "report.xlsx")
    assert not any(c.data_type in ("f", "e") or c.hyperlink for s in book for row in s for c in row)
    detail = api.tables[0].rows[0].values
    pdf = PdfReader(ROOT / "report.pdf")
    content = " ".join(page.extract_text() for page in pdf.pages)
    assert "DỮ LIỆU GIẢ LẬP" in content and "Không xác định" in content
    assert all(x not in content for x in ("#DIV/0!", "#REF!", "Infinity", "NaN"))
    assert any(p.mediabox.width > p.mediabox.height for p in pdf.pages)
    assert all(p.mediabox.width < p.mediabox.height for p in pdf.pages[:2])
    printed = PdfReader(ROOT / "print.pdf")
    sheets = [page.extract_text() for page in printed.pages]
    assert all(s.strip() for s in sheets)
    paper = " ".join(sheets)
    assert "DỮ LIỆU GIẢ LẬP" in paper and "Không xác định" in paper
    for output in (paper, content):
        normalized = " ".join(output.split())
        for expected_title in (
            "-3.454.650",
            "2026 - Hàng mới",
            "Không còn kinh doanh",
            "Chưa xác định",
            "Chi tiết hàng mới",
            "Không chia theo người",
        ):
            assert expected_title in normalized, expected_title
    assert all("Thiên Tiến" in p.extract_text() for p in pdf.pages)
    assert any(p.mediabox.width > p.mediabox.height for p in printed.pages)
    verify_cells(api, book)
    for pos, index, column in [
        (0, 0, 4),
        (0, 0, 3),
        (0, 0, 2),
        (1, 0, 2),
        (1, 0, 3),
        (5, 0, 0),
        (5, -1, 0),
    ]:
        amount = api.tables[pos].rows[index].values[column]
        assert amount is not None
        formatted = f"{amount:,}".replace(",", ".")
        assert formatted in content and formatted in paper
        assert grid[pos][index][column + 1] == formatted + " đ"
        print(api.tables[pos].key, column, amount)
    assert api.progress[0].completed.actual == detail[4]
    assert api.progress[0].forecast.actual == detail[2]
    assert api.progress[0].purchase.actual == api.tables[1].rows[0].values[2]
    summary = list(book.worksheets[0].values)[-len(api.progress) * 3 :]
    for i, scope in enumerate(api.progress):
        for j, m in enumerate((scope.completed, scope.forecast, scope.purchase)):
            summary_row = summary[i * 3 + j]
            assert str(summary_row[0]).startswith(scope.label) and summary_row[1] == m.actual
            assert summary_row[2] == m.plan
    filtered = Report.model_validate_json((ROOT / "filtered.json").read_text())
    assert filtered.scope == "Đà Nẵng" and filtered.data_date.isoformat() == "2026-11-30"
    assert len(filtered.progress) == 1
    expected = filtered.progress[0].completed.actual
    other_book = load_workbook(ROOT / "filtered.xlsx")
    assert other_book.worksheets[1]["F6"].value == expected
    other_pdf = PdfReader(ROOT / "filtered.pdf")
    text = " ".join(page.extract_text() for page in other_pdf.pages)
    assert f"{expected:,}".replace(",", ".") in text
    for doc in (text, str([tuple(s.values) for s in other_book])):
        assert "30/11/2026" in doc and "Đà Nẵng" in doc
        assert all(
            name not in doc for name in ("Tổng công ty", "Hà Nội", "Quy Nhơn", "Hồ Chí Minh")
        )
    print(
        "PASS",
        len(pdf.pages),
        "pages",
        len(book.worksheets),
        "sheets",
        len(sheets),
        "print",
        len(other_pdf.pages),
        "DN",
    )


if __name__ == "__main__":
    verify()
