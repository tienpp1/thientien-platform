"""Mẫu quyền §3 và giao phạm vi tại truy vấn theo §13, ADR-005."""

from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import ColumnElement, and_, false, true, tuple_

type Role = Literal["ceo", "admin", "branch_manager", "buyer", "sales", "staff", "tech_admin"]
type Module = Literal["quan_tri", "mo_chuoi", "kiem_dem", "admin"]
type Flag = Literal[
    "see_cost",
    "see_margin",
    "see_plan",
    "see_purchase",
    "export_data",
    "manage_users",
    "manage_rules",
    "manage_plans",
    "publish_report",
    "manage_documents",
    "manage_connections",
    "view_audit",
    "view_status",
]
type People = Literal["ALL", "SELF"] | list[str]


class Scope(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    modules: list[Module] = Field(default_factory=list)
    branch_codes: list[str] | None = Field(default_factory=list)
    kiot_codes: list[str] | None = Field(default_factory=list)
    buyer_scope: People = Field(default_factory=list)
    seller_scope: People = Field(default_factory=list)
    flags: dict[Flag, bool] = Field(default_factory=dict)


def template(role: Role, branches: list[str] | None = None) -> Scope:
    """Mẫu chỉ dùng khi cấp quyền, không suy quyền người dùng từ tên vai trò."""
    business: list[Flag] = ["see_cost", "see_margin", "see_plan", "see_purchase", "export_data"]
    if role in ("ceo", "admin", "branch_manager"):
        return Scope(
            modules=["quan_tri", "mo_chuoi", "admin", "kiem_dem"]
            if role == "admin"
            else ["quan_tri", "mo_chuoi"],
            branch_codes=(branches or []) if role == "branch_manager" else None,
            kiot_codes=None,
            buyer_scope="ALL",
            seller_scope="ALL",
            flags=dict.fromkeys(get_args(Flag.__value__) if role == "admin" else business, True),
        )
    if role == "buyer":
        return Scope(
            modules=["quan_tri"],
            branch_codes=branches,
            kiot_codes=None,
            buyer_scope="SELF",
            flags={"see_purchase": True, "see_cost": True},
        )
    if role == "sales":
        return Scope(
            modules=["quan_tri"],
            branch_codes=branches,
            kiot_codes=None,
            buyer_scope="ALL",
            seller_scope="SELF",
        )
    if role == "staff":
        return Scope(modules=["mo_chuoi"], branch_codes=branches or [], kiot_codes=None)
    if role == "tech_admin":
        return Scope(modules=["admin"], flags={"view_audit": True, "view_status": True})
    return Scope()


class AuthContext(BaseModel):
    user_id: int
    username: str
    full_name: str
    role: Role
    scope: Scope
    buyers: list[tuple[str, str]] = Field(default_factory=list, exclude=True)
    sellers: list[tuple[str, str]] = Field(default_factory=list, exclude=True)

    def allows(self, module: Module, *flags: Flag) -> bool:
        return module in self.scope.modules and all(self.scope.flags.get(f, False) for f in flags)


def _person_filter(
    allowed: People,
    aliases: list[tuple[str, str]],
    location: ColumnElement[str],
    name: ColumnElement[str] | None,
) -> ColumnElement[bool]:
    if allowed == "ALL":
        return true()
    if name is None:
        return false()
    if allowed == "SELF":
        return tuple_(location, name).in_(aliases)
    return name.in_(allowed)


def scope_filter(
    ctx: AuthContext,
    resource: Literal["inventory", "purchase", "sale"],
    *,
    branch: ColumnElement[str],
    kiot: ColumnElement[str],
    buyer: ColumnElement[str] | None = None,
    seller: ColumnElement[str] | None = None,
    requested_branches: list[str] | None = None,
    requested_kiots: list[str] | None = None,
) -> ColumnElement[bool]:
    """§13. Bổ sung WHERE trước GROUP BY, kể cả khi lọc qua AI hoặc xuất tệp."""
    if not ctx.allows("quan_tri") or resource not in ("inventory", "purchase", "sale"):
        return false()
    if resource == "purchase" and not ctx.allows("quan_tri", "see_purchase"):
        return false()
    s = ctx.scope
    filters = [_person_filter(s.buyer_scope, ctx.buyers, branch, buyer)]
    if resource == "sale":
        filters.append(_person_filter(s.seller_scope, ctx.sellers, kiot, seller))
    for col, codes in [
        (branch, s.branch_codes),
        (branch, requested_branches),
        (kiot, s.kiot_codes),
        (kiot, requested_kiots),
    ]:
        if codes is not None:
            filters.append(col.in_(codes))
    return and_(*filters)


def mask_row(
    ctx: AuthContext, row: dict[str, object], columns: dict[str, tuple[Flag, ...]]
) -> dict[str, object]:
    """§13. Mỗi báo cáo khai báo cột công khai bằng (), cột lạ bị loại."""
    return {
        key: row[key]
        for key, flags in columns.items()
        if key in row and ctx.allows("quan_tri", *flags)
    }
