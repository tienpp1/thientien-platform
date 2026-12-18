from datetime import UTC, datetime
from typing import Annotated, Literal, get_args

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.core.errors import ApiError
from app.core.security.credentials import hash_password
from app.modules.mo_chuoi.access.policy import account_change
from app.platform.audit.log import audit
from app.platform.auth.dependencies import DB, Current, require, revoke_sessions
from app.platform.models import (
    AuditLog,
    Branch,
    BuyerAlias,
    Kiot,
    SellerAlias,
    User,
    UserScope,
)
from app.platform.permissions.policy import Role, Scope, template

router = APIRouter(prefix="/api/admin", tags=["admin"])


type DisplayName = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[^0-9\r\n,]+$")]


class AssignedScope(Scope):
    buyers: dict[str, list[DisplayName]] = Field(default_factory=dict)
    sellers: dict[str, list[DisplayName]] = Field(default_factory=dict)


class Account(BaseModel):
    id: int
    username: str
    full_name: str
    role: Role
    status: Literal["active", "locked"]
    scope: AssignedScope


class Directory(BaseModel):
    users: list[Account]
    templates: dict[Role, Scope]
    branches: dict[str, str]
    kiots: dict[str, str]


class CreateUser(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{2,79}$")
    full_name: str = Field(min_length=1, max_length=100, pattern=r"\S")
    role: Role
    password: SecretStr
    scope: AssignedScope


class Status(BaseModel):
    status: Literal["active", "locked"]


class Event(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    at: datetime
    action: str
    result: str
    user_id: int | None
    object_type: str
    object_id: str | None
    detail: dict[str, str]


@router.get("/users")
def users(db: DB, ctx: Current, request: Request) -> Directory:
    require(db, request, ctx, "admin", "manage_users")
    buyers: dict[int, dict[str, list[str]]] = {}
    sellers: dict[int, dict[str, list[str]]] = {}
    for b in db.scalars(select(BuyerAlias)):
        buyers.setdefault(b.user_id, {}).setdefault(b.branch_code, []).append(b.buyer_name)
    for s in db.scalars(select(SellerAlias)):
        sellers.setdefault(s.user_id, {}).setdefault(s.kiot_code, []).append(s.raw_name)
    rows = db.execute(select(User, UserScope).join(UserScope).order_by(User.id))
    return Directory(
        users=[
            Account.model_validate(
                dict(
                    id=user.id,
                    username=user.username,
                    role=user.role,
                    full_name=user.full_name,
                    status=user.status,
                    scope=AssignedScope(
                        **Scope.model_validate(grant, from_attributes=True).model_dump(),
                        buyers=buyers.get(user.id, {}),
                        sellers=sellers.get(user.id, {}),
                    ),
                )
            )
            for user, grant in rows
        ],
        templates={role: template(role) for role in get_args(Role.__value__)},
        branches={b.code: b.name for b in db.scalars(select(Branch).order_by(Branch.sort_order))},
        kiots={k.code: k.name for k in db.scalars(select(Kiot).where(Kiot.is_active))},
    )


def save_scope(db: DB, user_id: int, scope: AssignedScope) -> None:
    branches = set(scope.branch_codes or []) | scope.buyers.keys()
    kiots = set(scope.kiot_codes or []) | scope.sellers.keys()
    if branches - set(db.scalars(select(Branch.code))) or kiots - set(
        db.scalars(select(Kiot.code))
    ):
        raise ApiError(422, "INVALID_SCOPE", "Chi nhánh hoặc Kiot không hợp lệ.")
    db.merge(UserScope(user_id=user_id, **scope.model_dump(exclude={"buyers", "sellers"})))
    db.execute(delete(BuyerAlias).where(BuyerAlias.user_id == user_id))
    db.execute(delete(SellerAlias).where(SellerAlias.user_id == user_id))
    for branch, names in scope.buyers.items():
        for name in names:
            db.add(BuyerAlias(branch_code=branch, buyer_name=name.strip(), user_id=user_id))
    for kiot, names in scope.sellers.items():
        for name in names:
            db.add(
                SellerAlias(
                    kiot_code=kiot,
                    raw_name=name.strip(),
                    display_name=name.strip(),
                    user_id=user_id,
                )
            )
    try:
        db.flush()
    except IntegrityError:
        raise ApiError(409, "ALIAS_CONFLICT", "Tên nhân viên tại đơn vị này đã được gán.") from None


@router.post("/users", status_code=201)
def create_user(body: CreateUser, db: DB, ctx: Current, request: Request) -> int:
    require(db, request, ctx, "admin", "manage_users")
    try:
        encoded = hash_password(body.password.get_secret_value(), body.username)
    except ValueError as error:
        raise ApiError(422, "WEAK_PASSWORD", str(error)) from None
    user = User(
        username=body.username,
        full_name=body.full_name.strip(),
        role=body.role,
        password_hash=encoded,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise ApiError(409, "DUPLICATE", "Tên đăng nhập đã được sử dụng.") from None
    account_change(db)
    save_scope(db, user.id, body.scope)
    account_change(db)
    audit(db, request, ctx.user_id, "user.create", target=user.id)
    return user.id


def target_user(db: DB, ctx: Current, request: Request, user_id: int) -> User:
    require(db, request, ctx, "admin", "manage_users")
    if ctx.user_id == user_id:
        raise ApiError(403, "SELF_EDIT", "Bạn không thể tự đổi quyền hoặc khóa tài khoản của mình.")
    user = db.get(User, user_id, with_for_update=True)
    if not user:
        raise ApiError(404, "NOT_FOUND", "Không tìm thấy tài khoản.")
    return user


@router.put("/users/{user_id}/scope", status_code=204)
def change_scope(user_id: int, body: AssignedScope, db: DB, ctx: Current, request: Request) -> None:
    target_user(db, ctx, request, user_id)
    account_change(db)
    save_scope(db, user_id, body)
    account_change(db)
    audit(db, request, ctx.user_id, "user.scope", target=user_id)


@router.put("/users/{user_id}/status", status_code=204)
def change_status(user_id: int, body: Status, db: DB, ctx: Current, request: Request) -> None:
    user = target_user(db, ctx, request, user_id)
    locked_at = datetime.now(UTC) if body.status == "locked" else None
    if locked_at:
        revoke_sessions(db, user_id, locked_at)
    account_change(db)
    user.status = body.status
    user.locked_at = locked_at
    account_change(db)
    audit(db, request, ctx.user_id, "user." + user.status, target=user_id)


@router.get("/audit")
def events(
    db: DB,
    ctx: Current,
    request: Request,
    before: int | None = None,
    limit: int = Query(50, ge=1, le=100),
) -> list[Event]:
    require(db, request, ctx, "admin", "view_audit")
    query = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if before is not None:
        query = query.where(AuditLog.id < before)
    return [Event.model_validate(row) for row in db.scalars(query)]
