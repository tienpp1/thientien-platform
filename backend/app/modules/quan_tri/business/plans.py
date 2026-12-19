"""§10. Lưới theo tháng, chỉ lưu các ô thay đổi đã xác thực."""

from datetime import date, datetime, timedelta
from hashlib import sha256
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, func, insert, select, tuple_
from sqlalchemy.dialects.postgresql import insert as upsert
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.platform.audit.log import audit
from app.platform.auth.dependencies import DB, Current, require
from app.platform.models import Branch, User

from ..pipeline import tables as t
from .changes import Command, Receipt, begin, invalid, record, stale, xlsx
from .roster import Person, directory, restrictions
from .workbook import read_rows, template

router = APIRouter(prefix="/api/plans", tags=["plans"])
SEGMENTS = ("SALE_OLD", "SALE_NEW", "BUY_OLD", "BUY_NEW")
type Key = tuple[str, str, str, str]


class Target(BaseModel):
    model_config = ConfigDict(extra="forbid")
    branch: str
    level: Literal["BRANCH", "SELLER", "BUYER"]
    segment: Literal["SALE_OLD", "SALE_NEW", "BUY_OLD", "BUY_NEW", "SALE", "BUY"]
    name: str
    amount: str | None

    @field_validator("amount")
    @classmethod
    def money(cls, v: str | None) -> str | None:
        if v is not None and (not 1 <= len(v) <= 18 or not v.isascii() or not v.isdecimal()):
            raise ValueError("Chỉ nhận số nguyên đồng từ 0 đến 18 chữ số.")
        return str(int(v)) if v is not None else None

    @property
    def key(self) -> Key:
        return self.branch, self.level, self.segment, self.name


class Budget(Target):
    restriction: str | None = None
    previous: str | None


class Grid(BaseModel):
    month: date
    branches: dict[str, str]
    rows: list[Budget]
    revision: str
    editable: bool
    released: date | None


class SavePlan(Command):
    month: date
    revision: str
    changes: list[Target] = Field(min_length=1, max_length=5000)


class Upload(BaseModel):
    month: date
    revision: str
    content: str = Field(max_length=2_800_000)


class PlanEdit(Target):
    before: str | None
    at: datetime
    actor: str
    change: int


def permission(db: DB, ctx: Current, request: Request, write: bool = False) -> dict[str, str]:
    require(
        db,
        request,
        ctx,
        "quan_tri",
        "see_plan",
        "see_purchase",
    )
    if write:
        require(db, request, ctx, "quan_tri", "manage_plans")
    s = ctx.scope
    if (
        s.kiot_codes is not None
        or s.buyer_scope != "ALL"
        or s.seller_scope != "ALL"
        or s.branch_codes == []
    ):
        raise ApiError(403, "PLAN_SCOPE", "Cần quyền xem đầy đủ chi nhánh.")
    q = select(Branch).order_by(Branch.sort_order)
    if s.branch_codes is not None:
        q = q.where(Branch.code.in_(s.branch_codes))
    branches = {b.code: b.name for b in db.scalars(q)}
    if not branches:
        raise ApiError(403, "PLAN_SCOPE", "Chưa có chi nhánh được giao.")
    return branches


def check_month(month: date) -> None:
    if month.day != 1 or month.year < 2:
        raise invalid("Kỳ kế hoạch phải là ngày đầu tháng.")


def grid(db: Session, branches: dict[str, str], month: date, editable: bool) -> Grid:
    check_month(month)
    previous = (month - timedelta(days=1)).replace(day=1)
    keys: set[Key] = {(b, "BRANCH", s, "") for b in branches for s in SEGMENTS}
    p = t.plans.c
    data = {}
    for r in db.execute(
        select(t.plans).where(p.branch_code.in_(branches), p.month.in_([previous, month]))
    ):
        key = r.branch_code, r.level, r.segment, r.key_name
        keys.add(key)
        data[r.month, key] = str(r.amount)
    released = db.execute(
        select(t.run.c.id, t.run.c.data_date)
        .where(t.run.c.status == "PUBLISHED")
        .order_by(t.run.c.data_date.desc())
        .limit(1)
    ).first()
    people: set[Person] = {(k[0], k[1], k[3]) for k in keys if k[1] != "BRANCH"}
    for level, table, person in (
        ("SELLER", t.v_sale, t.v_sale.c.seller_name),
        ("BUYER", t.v_purchase, t.v_purchase.c.buyer_name),
    ):
        candidates = select(table.c.branch_code, person).where(
            table.c.run_id == (released.id if released else -1),
            table.c.branch_code.in_(branches),
            ~table.c.is_internal,
        )
        if level == "BUYER":
            candidates = candidates.where(table.c.cu_moi == "OLD")
        people.update((b, level, n) for b, n in db.execute(candidates.distinct()) if n)
    links = directory(db, branches)
    locked = restrictions(people, links)
    keys.update((b, role, "BUY" if role == "BUYER" else "SALE", n) for b, role, n in people)
    rows = [
        Budget.model_validate(
            dict(
                branch=k[0],
                level=k[1],
                segment=k[2],
                name=k[3],
                restriction=locked.get((k[0], k[1], k[3])),
                amount=data.get((month, k)),
                previous=data.get((previous, k)),
            )
        )
        for k in sorted(keys)
    ]
    h = t.history.c
    last = db.scalar(
        select(func.max(h.change_id)).where(h.month == month, h.branch_code.in_(branches))
    )
    revision = sha256(
        repr(
            (
                last,
                month,
                sorted(links),
                [(r.key, r.amount, r.previous, r.restriction) for r in rows],
            )
        ).encode()
    ).hexdigest()
    return Grid(
        month=month,
        branches=branches,
        rows=rows,
        revision=revision,
        editable=editable,
        released=released.data_date if released else None,
    )


@router.get("")
def plans(db: DB, ctx: Current, request: Request, month: date | None = None) -> Grid:
    branches = permission(db, ctx, request)
    day = month or (
        db.scalar(select(func.max(t.run.c.data_date)).where(t.run.c.status == "PUBLISHED"))
        or date.today()
    ).replace(day=1)
    return grid(db, branches, day, ctx.allows("quan_tri", "manage_plans"))


@router.get("/history")
def history(month: date, db: DB, ctx: Current, request: Request, offset: int = 0) -> list[PlanEdit]:
    branches = permission(db, ctx, request, True)
    check_month(month)
    h = t.history.c
    rows = db.execute(
        select(t.history, User.full_name)
        .join(t.operation, h.change_id == t.operation.c.id)
        .join(User, t.operation.c.actor == User.id)
        .where(h.month == month, h.branch_code.in_(branches))
        .order_by(h.id.desc())
        .limit(100)
        .offset(max(0, offset))
    )
    return [
        PlanEdit(
            branch=r.branch_code,
            level=r.level,
            segment=r.segment,
            name=r.key_name,
            amount=None if r.after_amount is None else str(r.after_amount),
            before=None if r.before_amount is None else str(r.before_amount),
            at=r.created_at,
            actor=r.full_name,
            change=r.change_id,
        )
        for r in rows
    ]


@router.post("/receipt")
def plan_receipt(payload: SavePlan, db: DB, ctx: Current, request: Request) -> Receipt | None:
    branches = permission(db, ctx, request, True)
    if any(r.branch not in branches for r in payload.changes):
        raise ApiError(403, "PLAN_SCOPE", "Ngoài phạm vi chi nhánh.")
    return begin(db, ctx, payload)


@router.post("")
def save_plan(payload: SavePlan, db: DB, ctx: Current, request: Request) -> Receipt:
    branches = permission(db, ctx, request, True)
    if any(r.branch not in branches for r in payload.changes):
        raise ApiError(403, "PLAN_SCOPE", "Ngoài phạm vi chi nhánh.")
    if prior := begin(db, ctx, payload):
        return prior
    current = grid(db, branches, payload.month, True)
    if payload.revision != current.revision:
        raise stale()
    values = {r.key: r.amount for r in current.rows if not r.restriction}
    if len({r.key for r in payload.changes}) != len(payload.changes):
        raise invalid("Trùng chỉ tiêu.")
    rows = []
    for row in payload.changes:
        if row.key not in values:
            raise invalid("Nhân viên hoặc chỉ tiêu không hợp lệ trong kỳ.")
        old = values[row.key]
        if old != row.amount:
            rows.append(
                dict(
                    month=payload.month,
                    branch_code=row.branch,
                    level=row.level,
                    segment=row.segment,
                    key_name=row.name,
                    before_amount=int(old) if old is not None else None,
                    after_amount=int(row.amount) if row.amount is not None else None,
                )
            )
    if not rows:
        raise invalid("Không có thay đổi để lưu.")
    receipt = record(
        db, request, ctx, payload, "plan.update", {"month": str(payload.month), "cells": len(rows)}
    )
    db.execute(insert(t.history), [dict(r, change_id=receipt.change) for r in rows])
    to_clear = [r.key for r in payload.changes if r.amount is None]
    p = t.plans.c
    if to_clear:
        db.execute(
            delete(t.plans).where(
                p.month == payload.month,
                tuple_(p.branch_code, p.level, p.segment, p.key_name).in_(to_clear),
            )
        )
    entries = [
        dict(
            month=payload.month,
            branch_code=r.branch,
            level=r.level,
            segment=r.segment,
            key_name=r.name,
            amount=int(r.amount),
            updated_by=ctx.user_id,
        )
        for r in payload.changes
        if r.amount is not None and r.amount != values[r.key]
    ]
    if entries:
        stmt = upsert(t.plans)
        db.execute(
            stmt.on_conflict_do_update(
                constraint=t.plans.primary_key,
                set_={
                    "amount": stmt.excluded.amount,
                    "updated_by": ctx.user_id,
                    "updated_at": func.now(),
                },
            ),
            entries,
        )
    return receipt


@router.get("/template")
def plan_template(month: date, db: DB, ctx: Current, request: Request) -> Response:
    branches = permission(db, ctx, request, True)
    require(db, request, ctx, "quan_tri", "export_data")
    current = grid(db, branches, month, True)
    audit(db, request, ctx.user_id, "plan.export", object_type="plan")
    return xlsx(
        template(
            month,
            current.revision,
            [(r.key, r.amount) for r in current.rows if not r.restriction],
            demo=request.app.state.config.app_mode == "demo",
        ),
        "ke-hoach",
    )


@router.post("/preview")
def preview_plan(payload: Upload, db: DB, ctx: Current, request: Request) -> list[Target]:
    current = grid(db, permission(db, ctx, request, True), payload.month, True)
    if current.revision != payload.revision:
        raise stale()
    entries = read_rows(payload.content, current.month, current.revision)
    if set(entries) != {r.key for r in current.rows if not r.restriction}:
        raise invalid("Mẫu thiếu dòng hoặc có chỉ tiêu không hợp lệ.")
    return [
        Target.model_validate(
            {
                **r.model_dump(exclude={"previous", "restriction"}),
                "amount": r.amount if r.restriction else entries[r.key],
            }
        )
        for r in current.rows
    ]
