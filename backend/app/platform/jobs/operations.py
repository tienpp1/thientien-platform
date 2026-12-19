"""§18-21. Đồng hồ vận hành độc lập với Ngày dữ liệu của bộ mẫu."""

from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError
from app.modules.quan_tri.business.changes import Command, begin, latest, record, stale
from app.modules.quan_tri.business.products import CatalogPage, Filters, catalog
from app.modules.quan_tri.pipeline import tables as t
from app.modules.quan_tri.pipeline.run import process
from app.modules.quan_tri.reports.repository import publisher
from app.modules.quan_tri.rules.models import ProductGroup
from app.modules.quan_tri.sources.demo import SIZES, START, DemoSource
from app.platform.audit.log import audit
from app.platform.auth.dependencies import DB, Current, require
from app.platform.models import Kiot
from app.platform.permissions.policy import AuthContext

router = APIRouter(tags=["operations"])
PATH = "/api/operations"


class Simulation(Command):
    day: date


class SimulationResult(BaseModel):
    day: date
    run: int
    status: str


class SourceState(BaseModel):
    code: str
    name: str
    active: bool
    confirmed: bool


class BackupState(BaseModel):
    target: str
    attempted: datetime | None = None
    success: datetime | None = None
    restored: datetime | None = None
    failure: bool = False
    restore_failure: bool = False


class MonitorState(BaseModel):
    at: datetime
    alerts: list[str]
    configured: bool
    scheduled: bool


class Overview(BaseModel):
    monitor: MonitorState | None
    release: str
    checked_at: datetime
    worker_at: datetime | None
    worker_ok: bool
    day: date | None
    next_day: date | None
    can_simulate: bool
    sources: list[SourceState]
    last: SimulationResult | None
    last_at: datetime | None
    checks: dict[str, str]
    backups: list[BackupState]


def heartbeat(db: Session) -> None:
    stamp = datetime.now(UTC).isoformat()
    op = insert(t.settings).values(key="ops.heartbeat", value=stamp)
    db.execute(op.on_conflict_do_update(index_elements=["key"], set_={"value": op.excluded.value}))


def pulse(db: Session) -> datetime | None:
    value = db.scalar(select(t.settings.c.value).where(t.settings.c.key == "ops.heartbeat"))
    return datetime.fromisoformat(value) if value else None


def fresh(at: datetime | None, now: datetime) -> bool:
    return at is not None and timedelta() <= now - at < timedelta(seconds=100)


@router.get("/ready", include_in_schema=False)
def ready(request: Request, response: Response) -> dict[str, bool]:
    response.headers["Cache-Control"] = "no-store"
    ok = False
    try:
        engine = request.app.state.db_engine
        if engine is not None:
            with Session(engine) as db:
                db.execute(text("set local statement_timeout = 2000"))
                ok = fresh(pulse(db), datetime.now(UTC))
    except (SQLAlchemyError, ValueError):
        ok = False
    if not ok:
        response.status_code = 503
    return {"ready": ok}


def next_day(day: date | None) -> date | None:
    # Giới hạn theo năm cấu hình và kịch bản §25.7.
    return day + timedelta(days=1) if day and START <= day < date(START.year, 12, 31) else None


def permitted(config: Settings, ctx: AuthContext) -> bool:
    return (
        config.app_mode == "demo"
        and "app_mode" in config.model_fields_set
        and config.demo_simulation
        and config.llm_provider == "mock"
        and config.llm_allow_external is False
        and publisher(ctx)
        and ctx.allows("admin", "view_status")
        and ctx.scope.buyer_scope == ctx.scope.seller_scope == "ALL"
    )


@router.get(PATH)
def overview(db: DB, ctx: Current, request: Request) -> Overview:
    require(db, request, ctx, "admin", "view_status")
    cfg: Settings = request.app.state.config
    active = db.execute(
        select(t.run)
        .where(t.run.c.status == "PUBLISHED")
        .order_by(t.run.c.data_date.desc())
        .limit(1)
    ).first()
    last = db.execute(select(t.run).order_by(t.run.c.id.desc()).limit(1)).first()
    checks = (
        {r.code: r.status for r in db.execute(select(t.checks).where(t.checks.c.run_id == last.id))}
        if last
        else {}
    )
    day = active.data_date if active else None
    src = active.source_summary.get("sources", {}) if active else {}
    sources = [
        SourceState(
            code=k.code,
            name=k.name,
            active=k.is_active,
            confirmed=k.is_active and src.get(k.code) == k.source_type == "demo",
        )
        for k in db.scalars(select(Kiot).order_by(Kiot.code))
    ]
    at = pulse(db)
    now = datetime.now(UTC)
    backups = []
    for target in ("local", "offsite"):
        state = db.scalar(select(t.settings.c.value).where(t.settings.c.key == "ops." + target))
        if state or (target == "local" and cfg.backup_enabled):
            backups.append(BackupState(target=target, **(state or {})))
    monitor = db.scalar(select(t.settings.c.value).where(t.settings.c.key == "ops.monitor"))
    return Overview(
        monitor=MonitorState.model_validate(monitor) if monitor else None,
        release=cfg.release,
        checked_at=now,
        worker_at=at,
        worker_ok=fresh(at, now),
        day=day,
        next_day=next_day(day),
        can_simulate=permitted(cfg, ctx),
        sources=sources,
        last=SimulationResult(day=last.data_date, run=last.id, status=last.status)
        if last
        else None,
        last_at=last.run_at if last else None,
        checks=checks,
        backups=backups,
    )


@router.post(PATH + "/simulate")
def simulate(command: Simulation, db: DB, ctx: Current, request: Request) -> SimulationResult:
    require(db, request, ctx, "admin", "view_status")
    if not permitted(request.app.state.config, ctx):
        raise ApiError(403, "DEMO_ONLY", "Chỉ quản trị viên đủ quyền được mô phỏng trên bản demo.")
    prior = begin(db, ctx, command)
    if prior:
        receipt = db.execute(
            select(t.operation.c.action, t.operation.c.detail).where(
                t.operation.c.id == prior.change
            )
        ).one()
        if receipt.action != "demo.simulate":
            raise stale()
        return SimulationResult.model_validate(receipt.detail)
    _, day, _ = latest(db)
    target = next_day(day)
    if day != command.day or not target:
        raise stale()
    if {k.code: k.source_type for k in db.scalars(select(Kiot).where(Kiot.is_active))} != {
        k: "demo" for k in SIZES
    }:
        raise ApiError(409, "SOURCES", "Cần đủ năm nguồn giả lập đang hoạt động.")
    result = process(db, target, DemoSource().day(target))
    answer = SimulationResult(day=target, run=result.id, status=result.status)
    record(db, request, ctx, command, "demo.simulate", answer.model_dump(mode="json"), result.id)
    return answer


@router.get(PATH + "/count", response_model_exclude_unset=True)
def preview(
    db: DB,
    ctx: Current,
    request: Request,
    branch: str = "",
    buyer: str = "",
    year: str = "",
    group: ProductGroup | None = None,
    q: str = "",
    page: int = 1,
    run: int | None = None,
) -> CatalogPage:
    require(db, request, ctx, "kiem_dem")
    require(db, request, ctx, "quan_tri")
    if request.app.state.config.app_mode != "demo":
        raise ApiError(403, "DEMO_ONLY", "Chỉ xem trước trên bản demo.")
    if branch:
        allowed = select(Kiot.code).where(Kiot.is_active, Kiot.branch_code == branch)
        if ctx.scope.kiot_codes is not None:
            allowed = allowed.where(Kiot.code.in_(ctx.scope.kiot_codes))
        if (
            ctx.scope.branch_codes is not None and branch not in ctx.scope.branch_codes
        ) or not db.scalar(allowed.limit(1)):
            raise ApiError(403, "FORBIDDEN", "Chi nhánh nằm ngoài phạm vi kiểm đếm.")
    if len(q) > 180 or not 1 <= page <= 1000000:
        raise ApiError(422, "FILTER", "Kiểm tra lại mã hàng hoặc số trang.")
    result = catalog(
        db,
        ctx,
        Filters(
            branch=branch,
            buyer=[buyer] if buyer else [],
            year=year,
            group=group,
            q=q,
            stocked=True,
            page=page,
            run=run,
        ),
    )
    if not result.captured:
        raise ApiError(409, "MISSING_STOCK", "Ngày này chưa có bản chụp tồn kho.")
    audit(db, request, ctx.user_id, "count.preview", target=result.run, object_type="report_run")
    return result
