"""§8.3. Dùng cùng tiêu đề và giá trị đã lọc quyền."""

from .models import Column, Report, Row, Table, display

INK = "163354"
COLORS = {"neutral": INK, "green": "066947", "amber": "985200", "red": "B11C30"}
FILLS = ["D6E8FD", "E2F2F2", "F0F5FA", "FFFFFF"]


def heading(r: Report) -> list[str]:
    return [
        f"Báo cáo tháng {r.data_date:%m/%Y} · Lũy kế đến {r.data_date:%d/%m/%Y}",
        f"{r.scope}  |  Ngày báo cáo {r.report_date:%d/%m/%Y}  |  Bản #{r.run_id} · Đã phát hành",
        ("DỮ LIỆU GIẢ LẬP  |  " if r.demo else "")
        + f"Thời gian {r.data_date.day}/{r.days} · {display(r.elapsed, 'ratio')}"
        f"  |  Đồng bộ {r.synced_at}  |  Đơn vị VND",
    ]


def overview(r: Report) -> Table:
    """§8.3.1-2. Mỗi thẻ và mỗi thanh tiến độ là một dòng."""
    table = Table(
        key="summary",
        title="Tổng quan và tiến độ",
        heading="Chỉ tiêu",
        columns=[
            Column(title=c, unit="ratio" if c.startswith("%") else "vnd")
            for c in ("Thực tế", "Kế hoạch tháng", "Cần đạt", "% kế hoạch", "% tiến độ")
        ],
        rows=[],
    )
    for i, p in enumerate(r.progress):
        for title, m in (
            ("DT hoàn thành", p.completed),
            ("DT dự kiến", p.forecast),
            ("Thu mua", p.purchase),
        ):
            table.rows.append(
                Row(
                    label=p.label + " · " + title,
                    level=0 if i == 0 else 1,
                    values=[m.actual, m.plan, m.target, m.month, m.pace],
                    tones=["neutral", "neutral", "neutral", m.month_tone, m.pace_tone],
                )
            )
    return table


def notes(r: Report) -> list[str]:
    return [
        "Nguồn · " + ", ".join(r.sources),
        *r.warnings,
        *[
            f"{a.branch} · {'Bán hàng' if a.segment == 'SALE' else 'Mua hàng cũ'}"
            f" · Chi nhánh {display(a.target, 'vnd')} · Nhân viên {display(a.assigned, 'vnd')}"
            f" · Chênh {display(a.difference, 'vnd')} đ"
            for a in r.allocations
            if a.difference
        ],
        *["BLOCK · " + b + " · Giữ bản hợp lệ." for b in r.blocked],
    ]
