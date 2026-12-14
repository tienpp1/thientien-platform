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
    visible = any(i.code == "§10" for i in r.issues) or any(
        row.values[0] is not None for row in r.tables[0].rows
    )
    missing = "Chưa có kế hoạch" if visible else "Không hiển thị kế hoạch"
    for i, p in enumerate(r.progress):
        for title, m in (
            ("Doanh thu hoàn thành", p.completed),
            ("Doanh thu dự kiến", p.forecast),
            ("Thu mua", p.purchase),
        ):
            label = p.label + " · " + title
            if m.plan is None:
                label += " · " + missing
            elif not m.plan:
                label += " · Kế hoạch bằng 0"
            table.rows.append(
                Row(
                    label=label,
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
        "DT là doanh thu, KH là kế hoạch tháng. Dòng chi tiết đã nằm trong tổng phía trên.",
        *(
            ["Cần đạt đến ngày dữ liệu bằng KH nhân tỷ lệ thời gian đã qua."]
            if any(p.completed.pace is not None or p.purchase.pace is not None for p in r.progress)
            else []
        ),
        *(
            ["LNG là tỷ suất lợi nhuận gộp dự kiến."]
            if any(c.title == "LNG" for c in r.tables[1].columns)
            else []
        ),
        *(
            ["Chênh lệch phân bổ kế hoạch · Tổng nhân viên trừ kế hoạch chi nhánh."]
            if any(a.difference for a in r.allocations)
            else []
        ),
        *[
            f"{a.branch} · {'Bán hàng' if a.segment == 'SALE' else 'Thu mua hàng cũ'}"
            f" · Chi nhánh {display(a.target, 'vnd')} · Nhân viên {display(a.assigned, 'vnd')}"
            f" · Chênh {display(a.difference, 'vnd')} đ"
            for a in r.allocations
            if a.difference
        ],
        *["BLOCK · " + b + " · Giữ bản hợp lệ." for b in r.blocked],
    ]
