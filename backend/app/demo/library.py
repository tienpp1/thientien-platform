"""Add M7 once to an existing demo without reseeding identities or V1."""

from datetime import timedelta
from importlib.resources import files as resources
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from fpdf import FPDF
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import create_db_engine
from app.modules.mo_chuoi import files, service
from app.modules.mo_chuoi.access import policy
from app.modules.mo_chuoi.contracts import Change, DocumentTarget, Draft
from app.modules.mo_chuoi.models import Category, Delivery, Document, Read
from app.platform.models import User

from .documents import CATEGORIES, TOPICS, docx


def pdf(paragraphs: list[str]) -> bytes:
    doc = FPDF()
    doc.set_display_mode("default")
    doc.add_font("Roboto", "", str(resources("font_roboto").joinpath("files/Roboto-Regular.ttf")))
    doc.add_page()
    for i, paragraph in enumerate(paragraphs):
        doc.set_text_color(*((25, 62, 120) if i < 2 else (39, 52, 71)))
        doc.set_font("Roboto", "", 20 if i == 1 else 13)
        doc.multi_cell(0, 9, paragraph, new_x="LMARGIN", new_y="NEXT")
        doc.ln(5)
    return bytes(doc.output())


def seed(db: Session, root: Path, created: list[Path]) -> None:
    policy.lock(db)
    keys = [uuid5(NAMESPACE_URL, f"thientien.local/demo/library/{i}") for i in range(20)]
    if db.scalar(select(Document.id).where(Document.request_key.in_(keys))):
        print("Đã có bộ mẫu M7. Giữ nguyên kho và hạn đọc.")
        return
    directory = policy.Directory(db)
    users = dict(db.execute(select(User.username, User.id)).tuples().all())
    admin, staff = users["admin.demo"], users["nhanvien.demo"]
    today = policy.now().astimezone(policy.ZONE)
    folders = []
    for i, name in enumerate(CATEGORIES):
        parent = None
        for label in (
            name,
            ("Tiếp nhận và trưng bày", "Bàn giao và kiểm soát", "Hướng dẫn tra cứu")[i],
        ):
            item = db.scalar(
                select(Category).where(Category.name == label, Category.parent_id == parent)
            )
            if item is None:
                item = Category(
                    seed_key=f"{i}.{parent or 0}",
                    parent_id=parent,
                    name=label,
                    sort_order=(i + 1) * 10,
                )
                db.add(item)
                db.flush()
            parent = item.id
        assert parent is not None
        folders.append(parent)
    for i in sorted(range(len(TOPICS)), key=lambda i: (i not in (2, 7), i)):
        title, line = TOPICS[i]
        d = None
        rules = [
            DocumentTarget(company=True),
            DocumentTarget(branch="DN"),
            DocumentTarget(role="staff"),
            DocumentTarget(user_id=staff),
            DocumentTarget(role="ceo"),
        ]
        target = rules[i % len(rules)]
        required = i % 4 != 1
        for edition in range(2 if i == 0 else 1):
            at = today - timedelta(days=4 if i in (0, 2, 7) and not edition else 0)
            scope = ["DN"] if target.branch else None
            draft = Draft(
                request_key=keys[i],
                document_id=d.id if d else None,
                revision=d.revision if d else 0,
                branches=scope,
                category_id=folders[i // 7],
                title=title,
                description=f"Tài liệu minh họa cho buổi thực hành {title.lower()}.",
                tags=["Thực hành", ("Hàng hóa", "Nội bộ", "Tra cứu")[i // 7]],
                owner_user_id=admin,
                change_note="Bổ sung bước ghi nhận sai lệch"
                if edition
                else "Hướng dẫn thực hành ban đầu",
                effective_date=at.date(),
                must_read=required,
                read_deadline_days=2 if required else None,
                targets=[target],
            )
            d, v = service.edit(db, directory, draft, d, at)
            paragraphs = [
                "Tài liệu minh họa",
                title,
                "Thực hành tại cửa hàng",
                line,
                "Tự kiểm tra",
                "Nhờ một đồng nghiệp làm lại trên một ví dụ khác và so sánh kết quả.",
                "Ví dụ dùng để tập huấn, chưa phải quy định của doanh nghiệp.",
            ]
            if edition:
                paragraphs.append("Khi có sai lệch, ghi nhận nguyên nhân và chuyển cho quản lý ca.")
            ext = "docx" if i % 2 else "pdf"
            data = docx(paragraphs) if i % 2 else pdf(paragraphs)
            info = files.validate(f"{title} - bản {edition + 1}.{ext}", data)
            created.append(files.store(root, v, data, info, admin, at))
            service.index(db, v)
            if i == 18:
                continue
            body = Change(revision=d.revision)
            body.fingerprint = service.plan(db, directory, d, v, body, at, root).fingerprint
            service.release(db, directory, d, v, body, at, root)
            if not edition and i in (0, 7):
                delivery = db.scalar(
                    select(Delivery).where(Delivery.version_id == v.id, Delivery.user_id == staff)
                )
                assert delivery
                delivery.opened_at = at + timedelta(minutes=1)
                db.add(
                    Read(
                        document_id=d.id,
                        version_id=v.id,
                        user_id=staff,
                        read_at=at + timedelta(minutes=3),
                        late=False,
                    )
                )
            if i == 19:
                service.archive(db, d, d.revision, at)
    print(f"M7 · {len(keys)} tài liệu, {len(created)} phiên bản")


if __name__ == "__main__":
    config = Settings()
    engine = create_db_engine(config)
    if not engine or config.app_mode != "demo":
        raise SystemExit("Chỉ nạp kho trên cơ sở dữ liệu demo.")
    created: list[Path] = []
    try:
        with Session(engine) as session, session.begin():
            seed(session, config.document_root, created)
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise
