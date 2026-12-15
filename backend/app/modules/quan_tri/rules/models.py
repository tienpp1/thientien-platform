"""Kiểu đầu vào và kết quả thuần cho §6, không phụ thuộc nguồn dữ liệu."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator

type Kind = Literal["OLD", "NEW"]
type Group = Literal["G1", "G2", "G3", "G4"]
type ProductGroup = Group | Literal["PENDING"]
type Status = Literal["COMPLETED", "PENDING"]

GROUP_NAMES = {
    "G1": "Nội thất gia đình, nhà hàng khách sạn",
    "G2": "Đồ IT điện tử",
    "G3": "Đồ điện lạnh - điện dân dụng",
    "G4": "Nhóm khác",
    "PENDING": "CHỜ PHÂN LOẠI",
}
WARNING_NAMES = {
    "BUYER_CODE_NAME_MISMATCH": "Lệch tên thu mua Mã/Tên",
    "BUYER_UNKNOWN": "Chưa xác định người thu mua",
    "YEAR_CODE_NAME_MISMATCH": "Lệch năm nhập Mã/Tên",
    "DATE_CODE_NAME_MISMATCH": "Cùng người và năm nhưng lệch ngày nhập Mã/Tên",
    "INVALID_NAME_DATE": "Ngày trong tên hàng không hợp lệ",
    "INVALID_CODE_DATE": "Ngày trong mã không hợp lệ, dùng ngày trong tên",
    "FUTURE_YEAR": "Năm nhập lớn hơn năm hiện tại",
    "YEAR_FROM_LAST2": "Năm lấy từ 2 số cuối",
    "TEMP_CODE": "Mã tạm",
    "BRANCH_TRANSFER_PREFIX": "Tiền tố chuyển chi nhánh",
    "PREFIX_NEEDS_CONFIRM": "Tiền tố cần xác nhận",
    "BUYER_NOT_IN_PREFIX_TABLE": "Người ngoài bảng tiền tố",
    "PRICE_NOT_FOUND": "Không tìm thấy mã hoặc giá bán trong DS sản phẩm",
    "COST_MISSING": "Giá vốn 0/thiếu",
    "DUPLICATE_CODE_PRICE": "Trùng mã khác giá",
    "PRODUCT_GROUP_PENDING": "Chờ phân loại",
    "SEMANTIC_CONFLICT": "Xung đột ngữ nghĩa nhóm sản phẩm",
    "HCM_RULE_UNCONFIRMED": "Quy tắc Hồ Chí Minh chưa xác nhận",
    "INTERNAL_TRANSFER": "Điều chuyển nội bộ",
    "NO_IMAGE": "Chưa có ảnh",
}


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class KiotSpec(Record):
    branch: str
    mode: Literal["FORCE_OLD", "FORCE_NEW", "PER_ROW"]


class RuleConfig(Record):
    version: int = Field(gt=0)
    buyer_prefix: dict[str, dict[str, str]]
    unconfirmed_prefixes: dict[str, tuple[str, ...]]
    transfer_prefixes: tuple[str, ...]
    hn_new_categories: tuple[str, ...]
    qn_unknown_codes: tuple[str, ...]
    qn_sp_year: int
    dn_new_buyers: tuple[str, ...]
    dn_new_in_old_label: str
    hcm_prefix_branch: str
    hcm_brand_new: bool
    hcm_uncertain: bool
    hcm_default: Kind
    temp_code_patterns: tuple[str, ...]
    temp_code_year_mode: Literal["current_year", "unknown"]
    # TODO(verify): §25.11. R22 không quy định khi chỉ lệch ngày trong cùng năm.
    same_buyer_year_date_source: Literal["code", "name"] = "code"
    missing_is_discontinued: bool
    specific: dict[Group, tuple[str, ...]]
    electronics: tuple[str, ...]
    electrical: tuple[str, ...]
    furniture: tuple[str, ...]
    services: tuple[str, ...]
    other: tuple[str, ...]

    @field_validator("dn_new_in_old_label")
    @classmethod
    def validate_template(cls, value: str) -> str:
        if value.count("{year}") != 1 or any(c in value.replace("{year}", "") for c in "{}"):
            raise ValueError("Nhãn năm cần chứa đúng một trường {year}.")
        return value


class GroupRule(Record):
    kiot_code: str | None = None
    id: int
    scope: Literal["code", "family", "keyword"]
    pattern: str = Field(min_length=1)
    group_code: Group
    priority: int = 0
    active: bool = True


class RuleLine(Record):
    kiot: str
    code: str
    name: str = ""
    category: str = ""
    brand: str = ""
    source: Literal["PURCHASE", "02a", "02b", "STOCK", "PRODUCT"] = "STOCK"
    supplier: str = ""
    gross_value: StrictInt | None = None
    return_value: StrictInt | None = None
    net_value: StrictInt | None = None
    is_active: bool = True
    discontinued: bool = False
    close_value: int = Field(default=0, strict=True)
    doc_code: str = ""
    seller: str = ""
    amount: int = Field(default=0, strict=True)
    is_internal: bool = False


class Classification(Record):
    branch_code: str
    cu_moi: Kind
    buyer_name: str | None
    buyer_source: str | None
    import_date: date | None
    import_year_label: str
    product_group: ProductGroup
    product_group_rule_id: int | None
    family_key: str
    is_service: bool
    status: Status | None
    seller_name: str | None
    warnings: tuple[str, ...]
    blocks: tuple[str, ...]
    rule_version: int
    rule_ids: tuple[str, ...]
