import secrets
from datetime import UTC, datetime, timedelta

import pyotp
import pytest
from conftest import Platform
from sqlalchemy import select, text, update
from sqlalchemy.exc import DBAPIError

from app.core.security.credentials import digest, encrypt_totp
from app.core.security.csrf import SESSION
from app.platform.models import AuditLog, LoginSession, User

pytestmark = pytest.mark.integration


def test_csrf_login_cookie_logout(platform_db: Platform) -> None:
    p = platform_db
    assert p.client.post("/api/auth/login", json={}).status_code == 403
    old = p.csrf()
    assert p.login("admin.demo") == 200
    sid = p.client.cookies[SESSION]
    cookie = next(c for c in p.client.cookies.jar if c.name == SESSION)
    assert cookie.secure and cookie.has_nonstandard_attr("HttpOnly")
    assert cookie.get_nonstandard_attr("SameSite") == "lax"
    assert len(sid) == 43 and p.db.get(LoginSession, digest(sid)) is not None
    assert not p.db.get(LoginSession, sid)
    assert p.client.post("/api/auth/logout", headers=old).status_code == 403
    assert p.client.post("/api/auth/logout").status_code == 403
    assert p.client.post("/api/auth/logout", headers=p.csrf()).status_code == 204
    p.client.cookies.set(SESSION, sid)
    assert p.client.get("/api/auth/me").status_code == 401


def test_lockout_rate_limit_and_log(platform_db: Platform) -> None:
    p = platform_db
    assert p.login("admin.demo") == 200
    start = datetime.now(UTC)
    for _ in range(5):
        assert p.login("admin.demo", secrets.token_hex()) == 401
    assert p.login("admin.demo") == 401
    assert p.client.get("/api/auth/me").status_code == 401
    user = p.db.scalars(select(User).where(User.username == "admin.demo")).one()
    assert user.blocked_until and start + timedelta(minutes=15) <= user.blocked_until
    assert user.blocked_until <= datetime.now(UTC) + timedelta(minutes=15)
    user.blocked_until = start
    p.db.commit()
    assert p.login("admin.demo") == 200
    p.config.login_ip_limit = 8
    assert p.login("ceo.demo") == 429
    events = p.client.get("/api/admin/audit")
    assert events.status_code == 200
    assert "login.blocked" in events.text and "login.limited" in events.text
    assert p.config.demo_password and p.config.demo_password.get_secret_value() not in events.text
    assert "admin.demo" not in events.text
    with pytest.raises(DBAPIError, match="append-only"):
        p.db.execute(text("DELETE FROM audit_log WHERE false"))
    p.db.rollback()


@pytest.mark.parametrize("column", ["created_at", "expires_at"])
def test_session_expiry(platform_db: Platform, column: str) -> None:
    p = platform_db
    assert p.login("sales.demo") == 200
    session = p.db.get(LoginSession, digest(p.client.cookies[SESSION]))
    assert session
    assert (
        timedelta(hours=11, minutes=59)
        < session.expires_at - datetime.now(UTC)
        <= timedelta(hours=12)
    )
    setattr(session, column, datetime.now(UTC) - timedelta(days=7))
    p.db.commit()
    assert p.client.get("/api/auth/me").status_code == 401


def test_mandatory_totp_and_replay(platform_db: Platform) -> None:
    p = platform_db
    p.config.app_mode = "production"
    assert p.login("ceo.demo") == 401
    secret = pyotp.random_base32()
    encrypted = encrypt_totp(p.config, "ceo.demo", secret)
    assert secret.encode() not in encrypted
    p.db.execute(update(User).where(User.username == "ceo.demo").values(totp_secret_enc=encrypted))
    p.db.commit()
    assert p.login("ceo.demo") == 401
    otp = pyotp.TOTP(secret).now()
    assert p.login("ceo.demo", otp=otp) == 200
    assert p.login("ceo.demo", otp=otp) == 401


def test_admin_revocation_and_scope_reload(platform_db: Platform) -> None:
    p = platform_db
    assert p.login("sales.demo") == 200
    user = p.client.get("/api/auth/me").json()["user_id"]
    saved = p.client.cookies[SESSION]
    p.client.cookies.clear()
    assert p.login("admin.demo") == 200
    admin = p.client.cookies[SESSION]
    path = f"/api/admin/users/{user}"
    assert p.client.put(path + "/scope", json={}).status_code == 403
    assert p.client.put(path + "/scope", json={}, headers=p.csrf()).status_code == 204
    p.client.cookies.clear()
    p.client.cookies.set(SESSION, saved)
    assert p.client.get("/api/auth/me").json()["scope"]["modules"] == []
    p.client.cookies.set(SESSION, admin)
    for status in ["locked", "active"]:
        assert (
            p.client.put(path + "/status", json={"status": status}, headers=p.csrf()).status_code
            == 204
        )
    p.client.cookies.set(SESSION, saved)
    assert p.client.get("/api/auth/me").status_code == 401
    actions = set(p.db.scalars(select(AuditLog.action)))
    assert {"user.locked", "user.active", "user.scope"} <= actions


def test_passive_permission_check_does_not_extend_session(platform_db: Platform) -> None:
    p = platform_db
    assert p.login("sales.demo") == 200
    session = p.db.get(LoginSession, digest(p.client.cookies[SESSION]))
    assert session
    expires = datetime.now(UTC) + timedelta(minutes=15)
    session.expires_at = expires
    p.db.commit()
    assert p.client.get("/api/auth/me", headers={"X-Session-Check": "passive"}).status_code == 200
    p.db.refresh(session)
    assert session.expires_at == expires
    assert p.client.get("/api/auth/me").status_code == 200
    p.db.refresh(session)
    assert session.expires_at > expires
