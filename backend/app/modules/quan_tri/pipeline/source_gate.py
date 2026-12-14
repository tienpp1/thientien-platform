"""§5.2 và §14. Xác minh lô trước khi lưu bất kỳ dòng nào."""

from datetime import date

from ..sources.base import SourceBundle


def validate(day: date, bundles: list[SourceBundle], configured: dict[str, str]) -> str | None:
    if (
        not configured
        or len(configured) != len(bundles)
        or {b.kiot_code: b.source_type for b in bundles} != configured
    ):
        return "W003"
    for b in bundles:
        if b.data_date != day or not (
            b.products or b.purchase_lines or b.stock_lines or b.sale_lines
        ):
            return "W003"
        for key, items in (
            ("products", b.products),
            ("stock_lines", b.stock_lines),
            ("purchase_lines", b.purchase_lines),
            ("sale_lines", b.sale_lines),
        ):
            if key not in b.source_refs:
                return "W003"
            refs = b.source_refs[key]
            if (
                len(refs) != len(items)
                or len(set(refs)) != len(items)
                or any(not r.strip() for r in refs)
            ):
                return "C001"
        if any(
            not day.replace(day=1) <= item.doc_date <= day
            for item in b.purchase_lines + b.sale_lines
        ):
            return "C001"
        if any(p.gross_value - p.return_value != p.net_value for p in b.purchase_lines):
            return "C001"
        if any(
            s.open_qty + s.in_qty - s.out_qty != s.close_qty
            or s.open_value + s.in_value - s.out_value != s.close_value
            for s in b.stock_lines
        ):
            return "C009"
        if any(not x.product_code.strip() for x in (*b.stock_lines, *b.purchase_lines)):
            return "C013"
    return None
