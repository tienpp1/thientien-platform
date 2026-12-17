"""§3, §13, ADR-005. Selection never grants access to the underlying query."""

from app.platform.permissions.policy import AuthContext

from ..reports.repository import can_read, publisher
from .contracts import Intent, Stop, Tool


def available(ctx: AuthContext) -> set[Tool]:
    s = ctx.scope
    if (
        not ctx.allows("quan_tri")
        or s.branch_codes == []
        or s.kiot_codes == []
        or not s.buyer_scope
        or (s.buyer_scope == "SELF" and not ctx.buyers)
    ):
        return set()
    result = {Tool.SEARCH, Tool.QUALITY}
    if s.seller_scope and (s.seller_scope != "SELF" or ctx.sellers):
        result.add(Tool.SALE)
    if ctx.allows("quan_tri", "see_purchase"):
        result.add(Tool.BUY)
    if ctx.allows("quan_tri", "see_cost"):
        result.add(Tool.STOCK)
    if can_read(ctx):
        result.update({Tool.STATUS, Tool.CEO})
        if ctx.allows("quan_tri", "see_plan") and s.kiot_codes is None:
            result.add(Tool.PLAN)
        if publisher(ctx) and ctx.allows("quan_tri", "manage_rules"):
            result.add(Tool.GROUP)
    return result


def deny() -> Stop:
    return Stop("deny", "Tài khoản của bạn không có quyền xem nội dung hoặc phạm vi này.")


def check_branch(ctx: AuthContext, branch: str, kiots: dict[str, str]) -> None:
    """Reject an out-of-scope target even if its comparison is incomplete."""
    s = ctx.scope
    if (s.branch_codes is not None and branch not in s.branch_codes) or not any(
        v == branch and (s.kiot_codes is None or k in s.kiot_codes) for k, v in kiots.items()
    ):
        raise deny()


def check_candidates(ctx: AuthContext, i: Intent, kiots: dict[str, str]) -> None:
    """Check all potential tools up front. Execution still requires a concrete selection."""
    if i.movement:
        check(ctx, i.model_copy(update={"tools": [Tool.SALE, Tool.BUY]}), kiots)
    else:
        check(ctx, i, kiots)


def check(ctx: AuthContext, i: Intent, kiots: dict[str, str]) -> None:
    s = ctx.scope
    if not i.tools or not set(i.tools) <= available(ctx):
        raise deny()
    if i.company and (
        s.branch_codes is not None
        or s.kiot_codes is not None
        or s.buyer_scope != "ALL"
        or s.seller_scope != "ALL"
    ):
        raise deny()
    if (i.cost and not ctx.allows("quan_tri", "see_cost")) or (
        (i.margin or i.focus == "resale") and not ctx.allows("quan_tri", "see_margin", "see_cost")
    ):
        raise deny()
    if i.kiot and (
        i.kiot not in kiots or (s.kiot_codes is not None and i.kiot not in s.kiot_codes)
    ):
        raise deny()
    for b in (i.branch, i.compare_branch, kiots.get(i.kiot)):
        if b:
            check_branch(ctx, b, kiots)
    if i.kiot and i.branch and kiots[i.kiot] != i.branch:
        raise Stop("clarify", "Kiot và chi nhánh khác nhau. Bạn muốn xem nơi nào?")
    if i.kiot and any(t in i.tools for t in (Tool.PLAN, Tool.CEO)):
        raise Stop("clarify", "KPI và kế hoạch tính theo chi nhánh. Bạn muốn xem chi nhánh nào?")
    if (i.axis == "buyer" and s.buyer_scope != "ALL") or (
        i.axis == "seller" and s.seller_scope != "ALL"
    ):
        raise deny()
    if Tool.SALE in i.tools and s.seller_scope != "ALL" and i.rank:
        raise deny()
    if i.rank and i.axis == "branch":
        # A single authorized branch cannot establish a ranking.
        visible = {
            branch
            for kiot, branch in kiots.items()
            if (s.branch_codes is None or branch in s.branch_codes)
            and (s.kiot_codes is None or kiot in s.kiot_codes)
        }
        if len(visible) < 2:
            raise deny()
        if i.branch or i.kiot:
            raise Stop("clarify", "Bạn muốn so sánh các chi nhánh hay xem riêng một nơi?")
    for tool in i.tools:
        if i.axis and tool in AXES and i.axis not in AXES[tool]:
            raise Stop(
                "clarify",
                "Cách chia này chưa có cho chỉ tiêu đã chọn. Bạn muốn tách theo chi nhánh?",
            )


AXES = {
    Tool.SALE: {"branch", "cu_moi", "seller", "buyer", "product_group"},
    Tool.BUY: {"branch", "cu_moi", "buyer", "supplier"},
    Tool.STOCK: {"branch", "cu_moi", "buyer", "year_label", "product_group", "age_bucket"},
}
