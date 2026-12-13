"""Khởi tạo nền demo. Chạy lại không đặt lại mật khẩu, quyền hoặc trạng thái."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.core.security.credentials import hash_password
from app.platform.models import Branch, BuyerAlias, Kiot, SellerAlias, User, UserScope
from app.platform.permissions.policy import Role, template

ACCOUNTS: dict[str, tuple[str, Role, list[str] | None]] = {
    "ceo.demo": ("Giám đốc", "ceo", None),
    "admin.demo": ("Quản trị viên", "admin", None),
    "qlcn.danang.demo": ("Quản lý Đà Nẵng", "branch_manager", ["DN"]),
    "thumua.hoang.demo": ("Hoàng", "buyer", ["DN"]),
    "sales.demo": ("An", "sales", ["DN"]),
    "nhanvien.demo": ("Nhân viên", "staff", ["DN"]),
}
LOCATIONS = {"DN": "Đà Nẵng", "HN": "Hà Nội", "QN": "Quy Nhơn", "HCM": "Hồ Chí Minh"}


def seed_accounts(db: Session, config: Settings) -> None:
    if config.app_mode != "demo" or not config.demo_password:
        raise ValueError("Chỉ tạo tài khoản ảo khi APP_MODE=demo và đã đặt DEMO_PASSWORD.")
    for index, (code, name) in enumerate(LOCATIONS.items()):
        if not db.get(Branch, code):
            db.add(Branch(code=code, name=name, sort_order=index))
    db.flush()
    for code, branch, mode, suffix in [
        ("DN_CU", "DN", "FORCE_OLD", " · Hàng cũ"),
        ("DN_MOI", "DN", "FORCE_NEW", " · Hàng mới"),
        ("HN", "HN", "PER_ROW", ""),
        ("QN", "QN", "PER_ROW", ""),
        ("HCM", "HCM", "PER_ROW", ""),
    ]:
        if not db.get(Kiot, code):
            db.add(
                Kiot(
                    code=code,
                    branch_code=branch,
                    name=LOCATIONS[branch] + suffix,
                    source_type="demo",
                    cu_moi_mode=mode,
                )
            )
    db.flush()
    for username, (full_name, role, branches) in ACCOUNTS.items():
        if db.scalar(select(User).where(User.username == username)):
            continue
        user = User(
            username=username,
            full_name=full_name,
            role=role,
            password_hash=hash_password(config.demo_password.get_secret_value(), username),
        )
        db.add(user)
        db.flush()
        db.add(UserScope(user_id=user.id, **template(role, branches).model_dump()))
        if role == "buyer":
            db.add(BuyerAlias(user_id=user.id, branch_code="DN", buyer_name=full_name))
        if role == "sales":
            for kiot in ("DN_CU", "DN_MOI"):
                db.add(
                    SellerAlias(
                        user_id=user.id, kiot_code=kiot, raw_name=full_name, display_name=full_name
                    )
                )


if __name__ == "__main__":
    settings = Settings()
    engine = create_db_engine(settings)
    if not engine:
        raise SystemExit("Thiếu DATABASE_URL.")
    with Session(engine) as session, session.begin():
        seed_accounts(session, settings)
