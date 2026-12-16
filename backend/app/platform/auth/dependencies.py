from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security.credentials import digest
from app.core.security.csrf import SESSION
from app.platform.audit.log import audit
from app.platform.models import BuyerAlias, LoginSession, SellerAlias, User, UserScope
from app.platform.permissions.policy import AuthContext, Flag, Module, Scope

IDLE = timedelta(hours=12)
MAX_AGE = timedelta(days=7)


def database(request: Request, response: Response) -> Iterator[Session]:
    engine = request.app.state.db_engine
    if engine is None:
        raise ApiError(503, "DB_UNAVAILABLE", "Chưa kết nối được cơ sở dữ liệu.")
    response.headers["Cache-Control"] = "no-store"
    with Session(engine, expire_on_commit=False) as db:
        yield db
        db.commit()


DB = Annotated[Session, Depends(database, scope="function")]


def revoke_sessions(db: Session, user_id: int, at: datetime) -> None:
    db.execute(
        update(LoginSession)
        .where(LoginSession.user_id == user_id, LoginSession.revoked_at.is_(None))
        .values(revoked_at=at)
    )


def load_context(db: Session, user: User) -> AuthContext:
    grant = db.get(UserScope, user.id)
    if grant is None or user.status != "active":
        raise ApiError(403, "FORBIDDEN", "Tài khoản chưa được cấp quyền.")
    scope = Scope.model_validate(grant, from_attributes=True)
    ctx = AuthContext.model_validate(
        dict(
            user_id=user.id,
            username=user.username,
            full_name=user.full_name,
            role=user.role,
            scope=scope,
        )
    )
    if scope.buyer_scope == "SELF":
        ctx.buyers = [
            (branch, name)
            for branch, name in db.execute(
                select(BuyerAlias.branch_code, BuyerAlias.buyer_name).where(
                    BuyerAlias.user_id == user.id
                )
            )
        ]
    if scope.seller_scope == "SELF":
        ctx.sellers = [
            (kiot, name)
            for kiot, name in db.execute(
                select(SellerAlias.kiot_code, SellerAlias.display_name).where(
                    SellerAlias.user_id == user.id
                )
            )
        ]
    return ctx


def current_user(db: DB, request: Request) -> AuthContext:
    now = datetime.now(UTC)
    session = db.get(LoginSession, digest(request.cookies.get(SESSION, "")), with_for_update=True)
    if (
        session is None
        or session.revoked_at
        or session.expires_at <= now
        or session.created_at + MAX_AGE <= now
    ):
        raise ApiError(401, "SESSION_EXPIRED", "Vui lòng đăng nhập lại.")
    user = db.get(User, session.user_id)
    if not user or user.status != "active":
        raise ApiError(401, "ACCOUNT_LOCKED", "Tài khoản không hoạt động.")
    # Xác minh quyền thụ động không phải hoạt động của người dùng.
    if request.headers.get("X-Session-Check") != "passive":
        session.expires_at = min(now + IDLE, session.created_at + MAX_AGE)
    if user.role == "tech_admin":
        audit(db, request, user.id, "tech." + request.scope["route"].name)
    return load_context(db, user)


Current = Annotated[AuthContext, Depends(current_user)]


def require(db: Session, request: Request, ctx: AuthContext, module: Module, *flags: Flag) -> None:
    if not ctx.allows(module, *flags):
        audit(db, request, ctx.user_id, "access." + request.scope["route"].name, result="denied")
        db.commit()
        raise ApiError(403, "FORBIDDEN", "Tài khoản của bạn không có quyền thực hiện thao tác này.")
