"""Approved fragments only. Cache the fixed vocabulary, never a user query or result."""

import re
from functools import lru_cache

from app.platform.permissions.policy import AuthContext

from .contracts import Stop, Tool
from .policy import available, deny

VERSION = "M6.2"


@lru_cache(maxsize=1)
def entries() -> tuple[tuple[Tool, str, tuple[str, ...], str], ...]:
    return (
        (
            Tool.STOCK,
            "§6.6 · W001",
            ("w001",),
            (
                "Còn mã chờ phân loại. Chỉ bảng tồn theo nhóm bị chặn. Có thể "
                "xem tổng, theo năm nhập và người thu mua khi có bản chụp hợp "
                "lệ. Mở Phân loại để kiểm tra từng mã, xác minh sản phẩm mẹ với phụ kiện. "
                "Người có quyền xem trước tác động, duyệt và kiểm tra bản phát hành."
            ),
        ),
        (
            Tool.STOCK,
            "§6.6 · C073",
            ("c073",),
            (
                "Tên hàng và nhóm có thể xung đột. Cần xác minh sản phẩm "
                "trước khi duyệt. Bảng nhóm chưa thể phát hành."
            ),
        ),
        (
            Tool.STATUS,
            "§14 · CHECK GATE",
            ("block", "chan phat hanh"),
            (
                "Bản mới không qua đối soát. Hệ thống giữ bản hợp lệ trước đó "
                "nếu có. Quản trị viên cần kiểm tra nguồn và chạy lại."
            ),
        ),
        (
            Tool.PLAN,
            "§8.2 · §10",
            ("tien do", "ty le", "kpi"),
            (
                "Tỷ lệ tháng so kết quả với kế hoạch cả tháng. Tiến độ so với "
                "phần cần đạt đến ngày dữ liệu. Kế hoạch bằng 0 hoặc chưa có "
                "thì tỷ lệ chưa xác định."
            ),
        ),
        (
            Tool.PLAN,
            "M5 · §10",
            ("ke hoach", "phan bo"),
            (
                "Ở Kế hoạch tháng, chọn kỳ và chi nhánh. Người có quyền sửa "
                "xem lại rồi lưu. KPI chỉ đổi sau khi phát hành. Phân bổ thu "
                "mua so với hàng cũ."
            ),
        ),
        (
            Tool.STOCK,
            "§5.1 · §8.3",
            ("ton kho", "gia tri ton"),
            (
                "Giá trị tồn là giá trị cuối kỳ của bản chụp, kể cả âm. Ngày "
                "thiếu để trống. Không cộng các ngày với nhau."
            ),
        ),
        (
            Tool.SALE,
            "§7 · §8.2",
            ("doanh thu",),
            (
                "Doanh thu hoàn thành đã tính phiếu trả âm, loại điều chuyển "
                "nội bộ. Doanh thu dự kiến cộng thêm đơn chưa hoàn thành."
            ),
        ),
        (
            Tool.SEARCH,
            "M5 · §9",
            ("hang hoa", "tim hang"),
            (
                "Trong Hàng hóa, chọn chi nhánh, tìm theo tên hoặc mã, mở mã "
                "để xem lịch sử trong phạm vi được cấp."
            ),
        ),
    )


def lookup(ctx: AuthContext, text: str) -> None:
    for tool, source, keys, body in entries():
        if any(re.search(r"\b" + re.escape(k) + r"\b", text) for k in keys):
            if tool not in available(ctx):
                raise deny()
            raise Stop("answer", body, source + " · " + VERSION)
    raise Stop("clarify", "Chưa có căn cứ đã duyệt cho nội dung này. Bạn muốn xem chỉ tiêu nào?")
