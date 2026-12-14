"""§8.3. Khổ A4, phông nhúng, lặp đầu bảng, chia dải ngày."""

from importlib.resources import files
from itertools import batched

from fpdf import FPDF

from .models import Report, Table, display
from .presentation import COLORS, FILLS, INK, heading, notes, overview


def wrapped(pdf: FPDF, label: str, width: float) -> list[str]:
    lines = [""]
    for word in label.split():
        candidate = (lines[-1] + " " + word).strip()
        if pdf.get_string_width(candidate) <= width:
            lines[-1] = candidate
            continue
        if lines[-1]:
            lines.append("")
        for char in word:
            if pdf.get_string_width(lines[-1] + char) > width:
                lines.append("")
            lines[-1] += char
    return lines


def render(report: Report) -> bytes:
    pdf = FPDF()
    for style, face in [("", "Regular"), ("B", "Bold")]:
        path = files("font_roboto").joinpath(f"files/Roboto-{face}.ttf")
        pdf.add_font("Roboto", style, str(path))
    pdf.set_margin(9)
    pdf.set_auto_page_break(False)
    pdf.set_title(heading(report)[0])
    pdf.c_margin = 0

    def line(label: str, size: int = 9, bold: bool = False) -> None:
        pdf.set_font("Roboto", "B" if bold else "", size)
        pdf.set_text_color("#" + INK)
        pdf.multi_cell(pdf.epw, size * 0.49, label, new_x="LMARGIN", new_y="NEXT")

    def draw(
        texts: list[list[str]],
        widths: list[float],
        height: float,
        fill: str,
        colors: list[str],
        indent: int = 0,
    ) -> None:
        y = pdf.y
        x = pdf.l_margin
        for j, (lines, width, color) in enumerate(zip(texts, widths, colors, strict=True)):
            pdf.set_fill_color("#" + fill)
            pdf.rect(x, y, width, height, "F")
            pdf.set_text_color("#" + color)
            for i, label in enumerate(lines):
                pos = x + 1 + indent if j == 0 else x + width - 0.7 - pdf.get_string_width(label)
                pdf.text(pos, y + height / 2 + (i - (len(lines) - 1) / 2) * 3.2 + 0.9, label)
            x += width
        pdf.set_draw_color("#D7E2ED")
        pdf.line(pdf.l_margin, y, x, y)
        pdf.set_y(y + height)

    def page(table: Table, indices: tuple[int, ...], wide: bool) -> list[float]:
        pdf.add_page(orientation="L" if wide else "P")
        pdf.set_font("Roboto", "", 8)
        pdf.set_text_color("#" + INK)
        pdf.text(9, pdf.h - 5, f"Thiên Tiến   /   Trang {pdf.page_no()}")
        for index, label in enumerate(heading(report)):
            line(label, 13 if index == 0 else 9, index == 0)
        line(table.title, 11, True)
        if pdf.page_no() == 1:
            for note in notes(report):
                line(note, 8)
        if table.note:
            line(table.note)
        pdf.ln(2)
        if not table.rows:
            if not table.note:
                line("Không phát sinh.")
            return []
        first = 62 if wide else 40
        weights = [1 if table.columns[i].unit == "ratio" else 1.54 for i in indices]
        widths = [first, *[(pdf.epw - first) * w / sum(weights) for w in weights]]
        pdf.set_font("Roboto", "B", 8)
        headers = [table.heading, *[table.columns[i].title for i in indices]]
        labels = [
            wrapped(pdf, label, width - 2) for label, width in zip(headers, widths, strict=True)
        ]
        draw(labels, widths, 3 + 3.2 * max(map(len, labels)), INK, ["FFFFFF"] * len(widths))
        return widths

    for table in [overview(report), *report.tables]:
        wide = table.columns[0].unit == "day"
        if not table.rows:
            page(table, (), wide)
            continue
        for indices in batched(range(len(table.columns)), 7 if wide else len(table.columns)):
            widths = page(table, indices, wide)
            for row in table.rows:
                indent = row.level * 2
                numbers = [display(row.values[i], table.columns[i].unit) for i in indices]
                size = 9 if wide else 8
                style = "" if row.level == 3 else "B"
                pdf.set_font("Roboto", style, size)
                while any(
                    pdf.get_string_width(v) > w - 1.4
                    for v, w in zip(numbers, widths[1:], strict=True)
                ):
                    size -= 1
                    pdf.set_font("Roboto", style, size)
                label = wrapped(pdf, row.caption or row.label, widths[0] - indent - 2)
                height = max(6, 2 + len(label) * 3.2)
                if pdf.y + height > pdf.h - 10:
                    page(table, indices, wide)
                    pdf.set_font("Roboto", style, size)
                draw(
                    [label, *[[v] for v in numbers]],
                    widths,
                    height,
                    FILLS[row.level],
                    [INK, *[COLORS[row.tones[i]] for i in indices]],
                    indent,
                )

    return bytes(pdf.output())
