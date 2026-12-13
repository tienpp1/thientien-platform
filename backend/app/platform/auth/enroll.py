"""Cấp TOTP tại máy chủ. Đọc khóa từ đầu vào ẩn, không nhận secret qua đối số."""

from datetime import UTC, datetime
from getpass import getpass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.core.security.credentials import encrypt_totp, verify_totp
from app.platform.auth.dependencies import revoke_sessions
from app.platform.models import AuditLog, User


def enroll() -> None:
    config = Settings()
    engine = create_db_engine(config)
    if not engine:
        raise SystemExit("Thiếu DATABASE_URL.")
    name = input("Tên đăng nhập: ").strip().lower()
    secret = getpass("Khóa TOTP base32 trong trình quản lý mật khẩu: ").strip().upper()
    if len(secret) < 32 or not set(secret) <= set("ABCDEFGHIJKLMNOPQRSTUVWXYZ234567"):
        raise SystemExit("Khóa base32 phải có ít nhất 32 ký tự.")
    encrypted = encrypt_totp(config, name, secret)
    code = getpass("Mã xác nhận 6 số: ")
    now = datetime.now(UTC)
    if verify_totp(config, name, encrypted, code, now, None) is None:
        raise SystemExit("Mã không đúng.")
    with Session(engine) as db, db.begin():
        user = db.scalar(select(User).where(User.username == name).with_for_update())
        if not user:
            raise SystemExit("Không có tài khoản này.")
        user.totp_secret_enc = encrypted
        user.last_totp_step = None
        revoke_sessions(db, user.id, now)
        db.add(
            AuditLog(
                action="totp.enroll",
                result="ok",
                object_type="user",
                object_id=str(user.id),
                ip="local",
                detail={},
            )
        )
    print("Đã bật xác thực hai bước và thu hồi các phiên cũ.")


if __name__ == "__main__":
    enroll()
