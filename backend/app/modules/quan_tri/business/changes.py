"""§10, §13. Khóa cùng lúc với phát hành, ghi biên nhận trong cùng giao dịch."""

from datetime import date
from hashlib import sha256
from typing import Any
from uuid import UUID

from fastapi import Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import insert, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.platform.audit.log import audit
from app.platform.auth.dependencies import load_context
from app.platform.models import User, UserScope
from app.platform.permissions.policy import AuthContext

from ..pipeline import tables as t


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID


class Receipt(BaseModel):
    change: int
    run: int | None
    repeated: bool


def invalid(message: str) -> ApiError:
    return ApiError(422, "INVALID_CHANGE", message)


def stale() -> ApiError:
    return ApiError(409, "STALE", "Dữ liệu đã thay đổi. Hãy đối chiếu và tải lại trước khi lưu.")


def digest(command: Command) -> str:
    return sha256(command.model_dump_json().encode()).hexdigest()


def begin(db: Session, ctx: AuthContext, command: Command) -> Receipt | None:
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('quan_tri.publish'))"))
    prior = db.execute(
        select(t.operation).where(
            t.operation.c.actor == ctx.user_id, t.operation.c.request_key == str(command.request_id)
        )
    ).first()
    if prior:
        if prior.digest != digest(command):
            raise stale()
        return Receipt(change=prior.id, run=prior.run_id, repeated=True)
    return None


def record(
    db: Session,
    request: Request,
    ctx: AuthContext,
    command: Command,
    action: str,
    detail: dict[str, Any],
    run: int | None = None,
) -> Receipt:
    # Xác minh lại sau khi chờ khóa hoặc tái xử lý dài. Không gọi require
    # ở đây vì nhánh từ chối của require tự commit nhật ký M1.
    # Không chờ khóa ngược thứ tự khi quản trị viên khác đang khóa tài khoản.
    try:
        user = db.get(User, ctx.user_id, populate_existing=True, with_for_update={"nowait": True})
    except OperationalError as exc:
        if getattr(exc.orig, "sqlstate", None) != "55P03":
            raise
        raise stale() from exc
    grant = db.get(UserScope, ctx.user_id, populate_existing=True, with_for_update=True)
    if not user or not grant or load_context(db, user) != ctx:
        raise ApiError(403, "SCOPE_CHANGED", "Quyền đã thay đổi. Giao dịch đã hoàn tác.")
    change = db.execute(
        insert(t.operation)
        .values(
            actor=ctx.user_id,
            request_key=str(command.request_id),
            digest=digest(command),
            action=action,
            detail=detail,
            run_id=run,
        )
        .returning(t.operation.c.id)
    ).scalar_one()
    audit(db, request, ctx.user_id, action, target=change, object_type="business_change")
    return Receipt(change=change, run=run, repeated=False)


def latest(db: Session, day: date | None = None) -> tuple[int, date, int]:
    q = select(t.run.c.id, t.run.c.data_date, t.run.c.rule_version).where(
        t.run.c.status == "PUBLISHED"
    )
    if day:
        q = q.where(t.run.c.data_date == day)
    row = db.execute(q.order_by(t.run.c.data_date.desc()).limit(1)).first()
    if not row:
        raise ApiError(404, "NOT_PUBLISHED", "Chưa có dữ liệu phát hành cho ngày này.")
    return row.id, row.data_date, row.rule_version


def xlsx(content: bytes, name: str) -> Response:
    return Response(
        content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{name}.xlsx"',
            "Cache-Control": "private, no-store",
        },
    )
