"""C073 (R82). Từ điển kiểm tra độc lập với cấu hình phân nhóm."""

from .models import ProductGroup
from .normalize import terms

HOUSEHOLD_EXCEPTIONS = terms(
    (
        "bàn máy tính",
        "bàn để máy tính",
        "kệ để máy tính",
        "két",
        "máy tập",
        "máy chạy bộ",
        "máy spa",
        "bếp đá nướng",
    )
)
DISPLAY = terms(("máy tính", "bàn mixer", "màn hình", "bảng led", "biển led"))
ELECTRIC = terms(
    (
        "tủ lạnh",
        "tủ điện",
        "tủ đông",
        "máy lạnh",
        "bàn ủi",
        "sofa chỉnh điện",
        "ghế massage điện",
        "giường massage điện",
        "bàn nâng hạ điện",
    )
)
FURNITURE = terms(("sofa", "táp", "kệ", "bàn", "ghế", "giường"))


def conflicts(title: str, group: ProductGroup) -> bool:
    """R82. Kiểm tra cả kết quả do người dùng chọn, sau xử lý ngoại lệ."""
    if group == "PENDING":
        return False
    if HOUSEHOLD_EXCEPTIONS.search(title):
        return group != "G1"
    if DISPLAY.search(title):
        return group != "G2"
    if ELECTRIC.search(title):
        return group != "G3"
    return bool(FURNITURE.search(title)) and group != "G1"
