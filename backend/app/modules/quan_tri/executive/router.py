"""ADR-022. Append-only annual editions and explicitly confirmed monthly targets."""

from datetime import date, datetime
from uuid import uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, insert, select

from app.core.errors import ApiError
from app.platform.audit.log import audit
from app.platform.auth.dependencies import DB, Current
from app.platform.models import User

from ..business.changes import Command, begin, invalid, record, stale
from ..business.plans import permission
from ..pipeline import tables as t
from ..reports.repository import ZONE
from .annual import CODES, Edit, Month, Plan, change, unlocked
from .overview import ExecutiveOverview, overview

router = APIRouter(prefix="/api/executive", tags=["executive"])


@router.get("/overview")
def dashboard(db: DB, ctx: Current, request: Request, year: int | None = None) -> ExecutiveOverview:
    result = overview(db, ctx, year)
    audit(db, request, ctx.user_id, "overview.read", object_type="report")
    return result


def access(db: DB, ctx: Current, request: Request, write: bool = False) -> dict[str, str]:
    names = permission(db, ctx, request, write)
    if (
        ctx.scope.branch_codes is not None
        or not ctx.allows("quan_tri", "see_margin")
        or set(names) != set(CODES)
    ):
        raise ApiError(403, "SCOPE", "Cần quyền kế hoạch, biên và đầy đủ bốn chi nhánh.")
    return names


class AnnualVersion(BaseModel):
    id: int
    year: int
    number: int
    revision: int
    name: str
    plan: Plan
    author: str
    created: datetime
    archived: bool
    covered: list[int]
    switches: int


class Book(BaseModel):
    year: int
    today: date
    branches: dict[str, str]
    editable: bool
    export: bool
    open_months: list[int]
    blank: Plan
    versions: list[AnnualVersion]


@router.get("/years")
def years(db: DB, ctx: Current, request: Request, year: int) -> Book:
    branches = access(db, ctx, request)
    if not 1900 <= year <= 9999:
        raise invalid("Năm không hợp lệ.")
    ed = t.edition.c
    today = datetime.now(ZONE).date()
    versions = [
        AnnualVersion(
            id=r.id,
            year=r.year,
            number=r.number,
            revision=r.revision,
            name=r.name,
            plan=Plan.model_validate(r.payload["plan"]),
            author=r.full_name,
            created=r.created_at,
            archived=r.archived,
            covered=r.payload["covered"],
            switches=len(r.payload["switches"]),
        )
        for r in db.execute(
            select(t.edition, User.full_name)
            .select_from(t.edition)
            .join(t.operation, t.operation.c.id == ed.id)
            .join(User, User.id == t.operation.c.actor)
            .where(ed.year == year)
            .order_by(ed.id.desc())
        )
    ]
    return Book(
        year=year,
        today=today,
        branches=branches,
        open_months=unlocked(year, today),
        editable=ctx.allows("quan_tri", "manage_plans"),
        export=ctx.allows("quan_tri", "export_data"),
        blank=Plan(),
        versions=versions,
    )


class Calculation(BaseModel):
    year: int = Field(ge=1900, le=9999)
    original: Plan
    months: list[Month]
    edits: list[Edit] = Field(max_length=256)


@router.post("/preview")
def preview(data: Calculation, db: DB, ctx: Current, request: Request) -> Plan:
    access(db, ctx, request, True)
    if not data.months or not set(data.months) <= set(
        unlocked(data.year, datetime.now(ZONE).date())
    ):
        raise invalid("Chọn ít nhất một tháng chưa khóa.")
    return change(data.original, data.months, data.edits)


def check_selection(original: Plan, draft: Plan, year: int, months: list[int]) -> None:
    """Validate the same fixed cells before saving and before exporting a draft."""
    allowed = unlocked(year, datetime.now(ZONE).date())
    if not months or not set(months) <= set(allowed):
        raise invalid("Không có tháng hợp lệ hoặc kỳ đã khóa.")
    for i, row in enumerate(original.cells):
        if i % 12 + 1 not in months and row != draft.cells[i]:
            raise invalid(f"Tháng {i % 12 + 1} đã khóa hoặc chưa chọn.")


class Switch(BaseModel):
    before: Plan
    at: datetime
    months: list[Month]


class SaveYear(Command):
    year: int = Field(ge=1900, le=9999)
    name: str = Field(min_length=1, max_length=90)
    parent: int | None
    duplicate: bool
    archive: bool
    months: list[Month]
    plan: Plan
    switches: list[Switch] = Field(max_length=64)


@router.post("/years")
def save_year(data: SaveYear, db: DB, ctx: Current, request: Request) -> int:
    access(db, ctx, request, True)
    receipt = begin(db, ctx, data)
    if receipt:
        return receipt.change
    ed = t.edition.c
    prior = db.execute(select(t.edition).where(ed.id == data.parent)).first()
    if data.parent is not None and (not prior or prior.year != data.year):
        raise stale()
    if not data.name.strip() or data.name.strip()[0] in "=+-@":
        raise invalid("Đặt tên phiên bản hợp lệ.")
    if data.archive and (not prior or data.duplicate):
        raise invalid("Chọn bản cần lưu trữ.")
    current = Plan.model_validate(prior.payload["plan"]) if prior else Plan()
    if prior and not data.duplicate:
        latest = db.scalar(
            select(func.max(ed.id)).where(ed.year == data.year, ed.number == prior.number)
        )
        if latest != prior.id or prior.archived:
            raise stale()
        key = prior.sync_key
        number = prior.number
        revision = prior.revision + 1
        if data.archive and db.scalar(
            select(t.binding.c.id)
            .join(t.edition, t.binding.c.edition_id == ed.id)
            .where(ed.sync_key == key)
        ):
            raise invalid("Bản đã được tham chiếu, không thể lưu trữ.")
    else:
        number = (db.scalar(select(func.max(ed.number)).where(ed.year == data.year)) or 0) + 1
        key = str(uuid4())
        revision = 1
    if data.archive:
        if data.plan != current or data.switches or not prior or data.name != prior.name:
            raise stale()
    else:
        check_selection(current, data.plan, data.year, data.months)
        mode = current.mode
        for switch in data.switches:
            if switch.before.mode != mode:
                raise invalid("Kiểm tra lịch sử chuyển chế độ.")
            mode = "basis" if mode == "direct" else "direct"
        if data.plan.mode != mode:
            raise invalid("Thiếu lịch sử chuyển chế độ.")
    change_id = record(
        db,
        request,
        ctx,
        data,
        "plan.archive" if data.archive else "plan.year",
        {"year": data.year, "number": number, "revision": revision, "parent": data.parent},
    ).change
    db.execute(
        insert(t.edition).values(
            id=change_id,
            year=data.year,
            number=number,
            revision=revision,
            name=data.name.strip(),
            sync_key=key,
            archived=data.archive,
            payload={
                "plan": data.plan.model_dump(mode="json"),
                "months": data.months,
                "covered": sorted(
                    set(prior.payload["covered"] if prior else [])
                    | (set() if data.archive else set(data.months))
                ),
                "switches": [s.model_dump(mode="json") for s in data.switches],
            },
        )
    )
    return change_id
