"""Issue demo access from operator-supplied standard input, never argv or logs."""

import json
import sys
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.core.security.credentials import hash_password
from app.platform.auth.dependencies import revoke_sessions
from app.platform.models import AuditLog, User

from .accounts import ACCOUNTS


def issue(db: Session, passwords: dict[str, str]) -> None:
    if not passwords.keys() <= ACCOUNTS.keys() or len(set(passwords.values())) != len(passwords):
        raise ValueError("Mỗi tài khoản demo phải có mật khẩu riêng.")
    users = list(db.scalars(select(User).order_by(User.id).with_for_update()))
    if not ACCOUNTS.keys() <= {u.username for u in users}:
        raise ValueError("Thiếu tài khoản demo.")
    now = datetime.now(UTC)
    for u in users:
        if u.username in passwords:
            if u.role != ACCOUNTS[u.username][1]:
                raise ValueError("Cần rà lại vai trò trước khi cấp.")
            u.password_hash = hash_password(passwords[u.username], u.username)
            u.failed_attempts = 0
            u.blocked_until = None
            u.status = "active"
            u.locked_at = None
        else:
            u.status = "locked"
            u.locked_at = now
        revoke_sessions(db, u.id, now)
        db.add(
            AuditLog(
                user_id=None,
                action="demo.access",
                result="ok",
                object_type="user",
                object_id=str(u.id),
                detail={"status": u.status},
                ip="local",
            )
        )


if __name__ == "__main__":
    cfg = Settings()
    engine = create_db_engine(cfg)
    if (
        not engine
        or cfg.app_mode != "demo"
        or engine.url.database != "tt_demo"
        or engine.url.host != "postgres"
        or not cfg.demo_simulation
    ):
        raise SystemExit("Chỉ cấp trên đích demo đã kiểm tra.")
    with Session(engine) as session, session.begin():
        issue(session, json.load(sys.stdin))
