"""ADR-022. Demo stages are examples. A read receipt is never task progress."""

from datetime import date, datetime, timedelta

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.errors import ApiError
from app.modules.quan_tri.business.changes import Command, begin, record, stale
from app.modules.quan_tri.pipeline import tables as t
from app.platform.models import User

from .models import Document
from .router import AccessDep, reader_query

router = APIRouter(prefix="/api/roadmap")
STEPS = [
    ("Chuẩn bị", "Rà soát quy chuẩn tại cửa hàng", "quy chuẩn", 7),
    ("Chuẩn bị", "Bố trí khu trưng bày", "Trưng bày", 14),
    ("Vận hành thử", "Thực hành bàn giao ca", "Bàn giao ca", 21),
    ("Đánh giá", "Kiểm tra việc gắn nhãn sản phẩm", "Gắn nhãn", 28),
]


class TaskUpdate(BaseModel):
    at: datetime
    percent: int
    actor: str
    revision: int


class RoadTask(BaseModel):
    key: str
    stage: str
    label: str
    branch: str
    owner: str
    due: date
    document: int | None
    editable: bool
    history: list[TaskUpdate]


class Advance(Command):
    key: str
    revision: int
    percent: int = Field(strict=True, ge=0, le=100)


@router.get("")
def tasks(a: AccessDep) -> list[RoadTask]:
    if a.request.app.state.config.app_mode != "demo":
        raise ApiError(403, "DEMO", "Lộ trình mẫu chỉ dùng trong bản demo.")
    docs = [(d.id, v.title) for d, v, *_ in a.db.execute(reader_query(a).order_by(Document.id))]
    op = t.operation.c
    history: dict[str, list[TaskUpdate]] = {}
    for row in a.db.execute(
        select(t.operation, User.full_name)
        .join(User, op.actor == User.id)
        .where(op.action == "roadmap.progress", op.detail["branch"].astext.in_(a.directory.allowed))
        .order_by(op.id.desc())
    ):
        history.setdefault(row.detail["key"], []).append(
            TaskUpdate(
                at=row.created_at,
                actor=row.full_name,
                revision=row.id,
                percent=row.detail["percent"],
            )
        )
    items = []
    for b, name in a.directory.branches.items():
        if b not in a.directory.allowed:
            continue
        owner = next(
            (
                u
                for role in ("branch_manager", "staff", "admin")
                for u, m in a.directory.members.items()
                if m.role == role and b in m.branches
            ),
            None,
        )
        for i, (stage, label, keyword, days) in enumerate(STEPS):
            key = f"demo1-{b}-{i}"
            items.append(
                RoadTask(
                    key=key,
                    stage=stage,
                    label=label,
                    branch=name,
                    owner=a.directory.members[owner].name if owner else "Chưa giao",
                    due=date(2027, 1, 1) + timedelta(days=days),
                    document=next(
                        (d for d, title in docs if keyword.casefold() in title.casefold()), None
                    ),
                    editable=a.ctx.role != "ceo"
                    and (a.ctx.user_id == owner or a.ctx.allows("mo_chuoi", "manage_documents")),
                    history=history.get(key, []),
                )
            )
    return items


@router.post("")
def advance(a: AccessDep, command: Advance) -> int:
    prior = begin(a.db, a.ctx, command)
    task = next((t for t in tasks(a) if t.key == command.key), None)
    if not task or not task.editable:
        raise ApiError(403, "SCOPE", "Bạn không được cập nhật đầu việc này.")
    if prior:
        return prior.change
    if command.revision != (task.history[0].revision if task.history else 0):
        raise stale()
    return record(
        a.db,
        a.request,
        a.ctx,
        command,
        "roadmap.progress",
        {"key": task.key, "branch": task.key.split("-")[1], "percent": command.percent},
    ).change
