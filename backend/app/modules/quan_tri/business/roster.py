"""§10. Bí danh gắn tài khoản là căn cứ giao cá nhân của bản demo."""

from collections import defaultdict
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.platform.models import BuyerAlias, Kiot, SellerAlias, User, UserScope

from ..rules.normalize import clean

type Person = tuple[str, str, str]
type MappingRow = tuple[str, str, str, int, bool]

# TODO(verify): đối chiếu danh mục nhân sự và đơn vị nhận chỉ tiêu khi sang GĐ B.
LABELS = {
    "chưa xác định": "Chưa xác định người phụ trách",
    "không xác định": "Chưa xác định người phụ trách",
    "đồ gia dụng": "Nhóm hàng",
    "kho kiểm": "Bộ phận cần xác minh",
    "kiểm hàng": "Bộ phận cần xác minh",
}


def restrictions(people: set[Person], links: Iterable[MappingRow]) -> dict[Person, str]:
    identities: dict[Person, dict[int, bool]] = defaultdict(dict)
    names: dict[Person, set[str]] = defaultdict(set)
    for branch, level, name, uid, active in links:
        people.add((branch, level, name))
        ids = identities[branch, level, clean(name).casefold()]
        ids[uid] = ids.get(uid, False) or active
    for branch, level, name in people:
        names[branch, level, clean(name).casefold()].add(name)
    result = {}
    for key in people:
        b, level, name = key
        norm = clean(name).casefold()
        ids = identities[b, level, norm]
        if norm in LABELS:
            result[key] = LABELS[norm]
        elif not ids:
            result[key] = "Chưa xác minh nhân sự"
        elif len(ids) != 1 or len(names[b, level, norm]) != 1:
            result[key] = "Trùng tên, cần đối chiếu"
        elif not any(ids.values()):
            result[key] = "Ngừng hoạt động hoặc đã đổi phạm vi"
    return result


def directory(db: Session, branches: dict[str, str]) -> list[MappingRow]:
    refs: list[MappingRow] = []
    alias: type[BuyerAlias] | type[SellerAlias]
    for role, alias, branch, name in (
        ("BUYER", BuyerAlias, BuyerAlias.branch_code, BuyerAlias.buyer_name),
        ("SELLER", SellerAlias, Kiot.branch_code, SellerAlias.display_name),
    ):
        kiot = SellerAlias.kiot_code if role == "SELLER" else None
        stmt = (
            select(
                branch,
                name,
                User.id,
                User.status,
                UserScope.branch_codes,
                UserScope.kiot_codes,
                UserScope.modules,
            )
            .select_from(alias)
            .join(User, User.id == alias.user_id)
            .join(UserScope, UserScope.user_id == User.id)
            .where(branch.in_(branches))
        )
        if kiot is not None:
            stmt = stmt.add_columns(kiot).join(Kiot, Kiot.code == kiot).where(Kiot.is_active)
        for row in db.execute(stmt):
            b, n, uid, status, scope, stores, modules = row[:7]
            active = (
                status == "active"
                and "quan_tri" in modules
                and (scope is None or b in scope)
                and (stores is None or (kiot is not None and row[7] in stores))
            )
            refs.append((b, role, n, uid, active))
    return refs
