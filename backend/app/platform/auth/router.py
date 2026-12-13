import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import func, select, update

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.security.credentials import digest, verify_password, verify_totp
from app.core.security.csrf import ANONYMOUS, SESSION, csrf_token, set_cookie
from app.platform.audit.log import audit, client_ip
from app.platform.auth.dependencies import DB, IDLE, MAX_AGE, Current, load_context, revoke_sessions
from app.platform.models import AuditLog, LoginSession, User
from app.platform.permissions.policy import AuthContext

router = APIRouter(prefix="/api/auth", tags=["auth"])
LOCK_TIME = timedelta(minutes=15)


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: SecretStr = Field(max_length=256)
    otp: str = Field(default="", pattern=r"^([0-9]{6})?$")


class Token(BaseModel):
    token: str


@router.get("/csrf")
def csrf(request: Request, response: Response) -> Token:
    response.headers["Cache-Control"] = "no-store"
    token = csrf_token(request, response)
    assert token
    return Token(token=token)


@router.post("/login")
def login(body: Credentials, db: DB, request: Request, response: Response) -> AuthContext:
    config: Settings = request.app.state.config
    ip = client_ip(request)
    # Serialize the limit for an IP and the failure counter for an account.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext("login:" + ip))))
    now = datetime.now(UTC)
    attempts = db.scalar(
        select(func.count())
        .select_from(AuditLog)
        .where(
            AuditLog.action == "login", AuditLog.ip == ip, AuditLog.at > now - timedelta(minutes=1)
        )
    )
    if (attempts or 0) >= config.login_ip_limit:
        audit(db, request, None, "login.limited", result="denied")
        db.commit()
        raise ApiError(429, "RATE_LIMIT", "Quá nhiều lần đăng nhập. Vui lòng thử lại sau một phút.")

    user = db.scalar(
        select(User).where(User.username == body.username.strip().lower()).with_for_update()
    )
    active = (
        user is not None
        and user.status == "active"
        and (user.blocked_until is None or user.blocked_until <= now)
    )
    password_ok = verify_password(
        user.password_hash if user and active else None, body.password.get_secret_value()
    )
    ok = active and password_ok
    if user and ok:
        if user.totp_secret_enc:
            step = verify_totp(
                config, user.username, user.totp_secret_enc, body.otp, now, user.last_totp_step
            )
            ok = step is not None
            if ok:
                user.last_totp_step = step
        elif (config.app_mode == "production" or config.demo_require_totp) and user.role in {
            "admin",
            "ceo",
            "tech_admin",
        }:
            ok = False

    if not ok or user is None:
        if user and active:
            user.failed_attempts += 1
            if user.failed_attempts >= 5:
                user.blocked_until = now + LOCK_TIME
                user.failed_attempts = 0
                revoke_sessions(db, user.id, now)
                audit(db, request, user.id, "login.blocked", result="denied")
        audit(db, request, user.id if user else None, "login", result="denied")
        db.commit()
        raise ApiError(
            401, "LOGIN_FAILED", "Thông tin đăng nhập không đúng hoặc tài khoản đang bị khóa."
        )

    ctx = load_context(db, user)
    user.failed_attempts = 0
    user.blocked_until = None
    user.last_login_at = now
    if previous := request.cookies.get(SESSION):
        db.execute(
            update(LoginSession)
            .where(LoginSession.id_hash == digest(previous), LoginSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
    sid = secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            id_hash=digest(sid),
            user_id=user.id,
            expires_at=now + IDLE,
            ip=ip,
            user_agent=request.headers.get("user-agent", "")[:256],
        )
    )
    audit(db, request, user.id, "login")
    set_cookie(response, SESSION, sid, int(MAX_AGE.total_seconds()))
    set_cookie(response, ANONYMOUS, "", 0)
    return ctx


@router.get("/me")
def me(ctx: Current) -> AuthContext:
    return ctx


@router.post("/logout", status_code=204)
def logout(db: DB, ctx: Current, request: Request, response: Response) -> None:
    db.execute(
        update(LoginSession)
        .where(LoginSession.id_hash == digest(request.cookies[SESSION]))
        .values(revoked_at=datetime.now(UTC))
    )
    audit(db, request, ctx.user_id, "logout")
    set_cookie(response, SESSION, "", 0)
