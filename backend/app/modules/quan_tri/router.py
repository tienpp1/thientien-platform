"""§8, §13, §19. API chung cho báo cáo và xuất tệp."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from app.core.errors import ApiError
from app.platform.audit.log import audit
from app.platform.auth.dependencies import DB, Current

from .reports.export_excel import excel
from .reports.export_pdf import render
from .reports.jobs import rerun
from .reports.models import Report
from .reports.repository import blocked, can_read, publisher, releases, report

router = APIRouter(prefix="/api/reports", tags=["reports"])


def deny(db: DB, ctx: Current, request: Request) -> None:
    audit(db, request, ctx.user_id, "report.denied", result="denied", object_type="report")
    db.commit()
    raise ApiError(403, "FORBIDDEN", "Không có quyền thực hiện thao tác này.")


@router.get("/ceo")
def ceo(
    response: Response,
    db: DB,
    ctx: Current,
    request: Request,
    day: date | None = None,
    branch: str | None = None,
    run_id: int | None = None,
) -> Report:
    if not can_read(ctx):
        deny(db, ctx, request)
    data = report(db, ctx, request.app.state.config.app_mode == "demo", day, branch, run_id)
    response.headers["Cache-Control"] = "private, no-store"
    audit(db, request, ctx.user_id, "report.view", target=data.run_id, object_type="report")
    return data


@router.get("/ceo/{kind}")
def download(
    kind: Literal["pdf", "xlsx", "print"],
    run_id: int,
    db: DB,
    ctx: Current,
    request: Request,
    day: date,
    branch: str | None = None,
) -> Response:
    if not can_read(ctx) or not ctx.allows("quan_tri", "export_data"):
        deny(db, ctx, request)
    data = report(db, ctx, request.app.state.config.app_mode == "demo", day, branch, run_id)
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    audit(db, request, ctx.user_id, "report." + kind, target=data.run_id, object_type="report")
    if kind == "print":
        return Response(data.model_dump_json(), media_type="application/json", headers=headers)
    headers["Content-Disposition"] = f'attachment; filename="Thien-Tien-{day}-{run_id}.{kind}"'
    if kind == "pdf":
        return Response(render(data), media_type="application/pdf", headers=headers)
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(excel(data), media_type=mime, headers=headers)


class Notice(BaseModel):
    date: date | None
    failures: list[str]


@router.get("/notice")
def notice(db: DB, ctx: Current, request: Request, response: Response) -> Notice:
    tech = ctx.allows("admin", "view_status")
    if not tech and not can_read(ctx):
        deny(db, ctx, request)
    response.headers["Cache-Control"] = "private, no-store"
    available = releases(db, ctx)
    return Notice(
        date=available[0].data_date if available else None,
        failures=blocked(db) if tech or publisher(ctx) else [],
    )


class Command(BaseModel):
    run_id: int
    day: date
    action: Literal["rerun", "accept"]


class Job(BaseModel):
    run_id: int
    status: str
    failed: list[str]


@router.post("/ceo")
def run(command: Command, db: DB, ctx: Current, request: Request) -> Job:
    if not can_read(ctx) or not publisher(ctx):
        deny(db, ctx, request)
    report(db, ctx, request.app.state.config.app_mode == "demo", command.day, None, command.run_id)
    result = rerun(db, command.day, command.run_id, ctx.user_id, command.action == "accept")
    audit(
        db,
        request,
        ctx.user_id,
        "report." + command.action,
        target=result.id,
        object_type="report",
        result=result.status,
    )
    return Job(run_id=result.id, status=result.status, failed=sorted(result.failed))
