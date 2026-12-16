"""§6.2, §6.6, §7. Xác nhận có phiên bản qua đúng đường phát hành §8.5."""

import re
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, insert, select, update
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.platform.audit.log import audit
from app.platform.auth.dependencies import DB, Current, require
from app.platform.models import Branch, Kiot, User

from ..classification.models import ProductGroupRule, RuleConfigVersion
from ..pipeline import tables as t
from ..reports.jobs import rerun
from ..reports.repository import blocked, can_read, publisher
from ..rules.models import GROUP_NAMES, Group, RuleConfig
from ..rules.normalize import clean, fold, words
from .changes import Command, Receipt, begin, digest, invalid, latest, record, stale
from .impact import Impact, Proposal, assess

router = APIRouter(prefix="/api/classification", tags=["classification"])


def guard(db: DB, ctx: Current, request: Request) -> None:
    require(db, request, ctx, "quan_tri", "manage_rules", "publish_report")
    if not publisher(ctx) or not can_read(ctx):
        raise ApiError(403, "GLOBAL", "Cần quyền quản trị toàn công ty và phát hành báo cáo.")


class Pending(BaseModel):
    id: int
    branch: str
    kiot: str
    source: str
    code: str
    name: str
    family: str
    reason: str
    size: int


class Learned(BaseModel):
    scope: str
    id: int
    kiot_code: str | None
    pattern: str
    group_code: str
    created_at: datetime
    actor: str
    active: bool
    note: str | None


class Review(BaseModel):
    run: int
    day: date
    version: int
    branches: dict[str, str]
    kiots: dict[str, str]
    groups: dict[str, str]
    total: int
    matches: int
    pending: list[Pending]
    rules: list[Learned]


@router.get("")
def review(
    db: DB,
    ctx: Current,
    request: Request,
    q: str = "",
    branch: str = "",
    reason: str = "",
    page: int = Query(1, ge=1, le=100000),
) -> Review:
    guard(db, ctx, request)
    run, day, version = latest(db)
    a = t.queue.c
    pending = (
        select(
            t.queue,
            Kiot.branch_code,
            Kiot.source_type,
            func.count().over(partition_by=a.family_key).label("size"),
        )
        .join(Kiot, Kiot.code == a.kiot_code)
        .where(a.status == "PENDING")
        .subquery()
    )
    c = pending.c
    stmt = select(pending)
    if branch:
        stmt = stmt.where(c.branch_code == branch)
    if reason:
        stmt = stmt.where(c.reason == reason)
    if q.strip():
        stmt = stmt.where(
            func.lower(
                func.unaccent(func.concat_ws(" ", c.product_name, c.product_code, c.family_key))
            ).contains(fold(q), autoescape=True)
        )
    rows = db.execute(stmt.order_by(c.family_key, c.id).offset((page - 1) * 15).limit(15))
    rules = db.execute(
        select(ProductGroupRule, User.full_name)
        .join(User, User.id == ProductGroupRule.created_by)
        .order_by(ProductGroupRule.id.desc())
    )
    return Review(
        run=run,
        day=day,
        version=version,
        branches={b.code: b.name for b in db.scalars(select(Branch))},
        kiots={k.code: k.branch_code for k in db.scalars(select(Kiot))},
        groups={k: v for k, v in GROUP_NAMES.items() if k != "PENDING"},
        total=db.scalar(select(func.count()).select_from(pending)) or 0,
        matches=db.scalar(select(func.count()).select_from(stmt.subquery())) or 0,
        pending=[
            Pending(
                id=r.id,
                branch=r.branch_code,
                kiot=r.kiot_code,
                source=r.source_type,
                code=r.product_code,
                name=r.product_name,
                family=r.family_key,
                reason=r.reason,
                size=r.size,
            )
            for r in rows
        ],
        rules=[Learned.model_validate({**vars(rule), "actor": actor}) for rule, actor in rules],
    )


class Decision(Command):
    run: int
    note: str = Field(default="", max_length=250)


class RuleCommand(Decision):
    preview: str = ""
    parent: str = Field(default="", max_length=120)


class Approval(RuleCommand):
    item: int
    scope: Literal["code", "family", "keyword"]
    keyword: str = Field(default="", max_length=100)
    group: Group


class Revision(RuleCommand):
    rule: int
    group: Group | None


class Prefix(Decision):
    branch: str
    prefix: str
    name: str = Field(max_length=100)


class Partner(BaseModel):
    kiot: str
    kind: Literal["SUPPLIER", "CUSTOMER"]
    code: str
    name: str
    branch: str
    confirmed: bool


class Confirmation(Decision):
    kiot: str
    kind: Literal["SUPPLIER", "CUSTOMER"]
    code: str
    branch: str | None


class Activity(BaseModel):
    at: datetime
    actor: str
    action: str
    run: int
    summary: str
    reason: str
    parent: str
    affected: int | None


class Options(BaseModel):
    prefixes: dict[str, dict[str, str]]
    partners: list[Partner]
    history: list[Activity]


def partners(db: Session, run: int) -> list[Partner]:
    known = {
        (r.kiot_code, r.partner_type, r.partner_code): Partner(
            kiot=r.kiot_code,
            kind=r.partner_type,
            code=r.partner_code,
            name=r.partner_name,
            branch=r.counterpart_branch,
            confirmed=r.confirmed_at is not None and r.confirmed_by is not None,
        )
        for r in db.execute(select(t.partners))
    }
    names = {b.code: fold(b.name) for b in db.scalars(select(Branch))}
    for kind, table, code, name in (
        ("CUSTOMER", t.sale, t.sale.c.customer_code, t.sale.c.customer_name),
        ("SUPPLIER", t.purchase, t.purchase.c.supplier_code, t.purchase.c.supplier_name),
    ):
        source = table.c.kiot_code
        for kiot, origin, partner, label in db.execute(
            select(source, Kiot.branch_code, code, name)
            .join(Kiot, Kiot.code == source)
            .where(table.c.run_id == run, code != "")
            .distinct()
            .order_by(name)
        ):
            key = (kiot, kind, partner)
            if key in known:
                continue
            value = fold(label.replace("_", " "))
            found = [k for k, n in names.items() if k != origin and n in value]
            if found or "thien tien" in value:
                known[key] = Partner.model_validate(
                    dict(
                        kiot=kiot,
                        kind=kind,
                        code=partner,
                        name=label,
                        branch=found[0] if len(found) == 1 else "",
                        confirmed=False,
                    )
                )
    return list(known.values())


@router.get("/settings")
def options(db: DB, ctx: Current, request: Request, offset: int = Query(0, ge=0)) -> Options:
    guard(db, ctx, request)
    run, _, _ = latest(db)
    active = db.scalars(select(RuleConfigVersion).where(RuleConfigVersion.is_active)).one()
    rows = db.execute(
        select(t.operation, User.full_name)
        .join(User, User.id == t.operation.c.actor)
        .where(t.operation.c.run_id.is_not(None))
        .order_by(t.operation.c.id.desc())
        .offset(offset)
        .limit(50)
    )
    return Options(
        prefixes=active.config["buyer_prefix"],
        partners=partners(db, run),
        history=[
            Activity(
                at=r.created_at,
                actor=r.full_name,
                action=r.action,
                run=r.run_id,
                summary=r.detail["summary"],
                reason=r.detail.get("note", ""),
                parent=r.detail.get("parent", ""),
                affected=r.detail.get("impact", {}).get("changed"),
            )
            for r in rows
        ],
    )


def proposal(db: Session, cmd: Approval | Revision) -> Proposal:
    old = None
    selected = None
    if isinstance(cmd, Approval):
        item = db.execute(
            select(t.queue).where(t.queue.c.id == cmd.item, t.queue.c.status == "PENDING")
        ).first()
        if not item:
            raise stale()
        selected = (item.kiot_code, item.product_code)
        origin = f"{item.kiot_code} · {item.product_code}"
        scope: str = cmd.scope
        kiot = item.kiot_code if scope == "code" else None
        pattern = {
            "code": item.product_code,
            "family": item.family_key,
            "keyword": words(cmd.keyword),
        }[scope]
        if not pattern or (
            scope == "keyword" and f" {pattern} " not in f" {words(item.product_name)} "
        ):
            raise invalid("Từ khóa cần là cụm từ có trong tên hàng.")
        if db.scalar(
            select(ProductGroupRule.id).where(
                ProductGroupRule.active,
                ProductGroupRule.scope == scope,
                ProductGroupRule.pattern == pattern,
                ProductGroupRule.kiot_code == kiot,
            )
        ):
            raise invalid("Quy tắc đã có. Hãy sửa trong lịch sử quy tắc.")
    else:
        old = db.get(ProductGroupRule, cmd.rule)
        if not old or not old.active:
            raise stale()
        if cmd.group == old.group_code:
            raise invalid("Nhóm chưa thay đổi.")
        origin = f"#{old.id}"
        scope, kiot, pattern = old.scope, old.kiot_code, old.pattern
    return Proposal.model_validate(
        dict(
            scope=scope,
            kiot_code=kiot,
            pattern=pattern,
            priority=old.priority if old else 0,
            origin=origin,
            selected=selected,
            old=old.id if old else None,
            group=cmd.group,
        )
    )


def forecast(db: Session, cmd: Approval | Revision) -> Impact:
    run, day, _ = latest(db)
    if run != cmd.run:
        raise stale()
    return assess(db, run, day, proposal(db, cmd), digest(cmd.model_copy(update={"preview": ""})))


@router.post("/preview")
def preview(cmd: Approval | Revision, db: DB, ctx: Current, request: Request) -> Impact:
    guard(db, ctx, request)
    return forecast(db, cmd)


def learn(db: Session, actor: int, cmd: Approval | Revision, impact: Impact) -> str:
    p = impact.scope
    scope, kiot, pattern = p.scope, p.kiot_code, p.pattern
    old = db.get(ProductGroupRule, p.old) if p.old is not None else None
    if old:
        old.active = False
        db.flush()
    previous = f"#{old.id} {old.group_code}" if old else "Chờ phân loại"
    if cmd.group is None:
        return f"{previous} · {pattern} → Vô hiệu hóa"
    if cmd.group == "G4" and not clean(cmd.note):
        raise invalid("Cần ghi căn cứ xác nhận Nhóm khác.")
    rule = ProductGroupRule(
        scope=scope,
        kiot_code=kiot,
        pattern=pattern,
        group_code=cmd.group,
        priority=old.priority if old else 0,
        created_by=actor,
        active=True,
        note=clean(cmd.note),
    )
    db.add(rule)
    db.flush()
    return f"{previous} · {kiot or 'Toàn công ty'} · {pattern} → #{rule.id} {cmd.group}"


def set_partner(db: Session, actor: int, cmd: Confirmation) -> str:
    source = db.get(Kiot, cmd.kiot)
    current = next(
        (
            p
            for p in partners(db, cmd.run)
            if (p.kiot, p.kind, p.code) == (cmd.kiot, cmd.kind, cmd.code)
        ),
        None,
    )
    if (
        not source
        or not current
        or (not cmd.branch and not current.confirmed)
        or (
            cmd.branch is not None
            and (not db.get(Branch, cmd.branch) or cmd.branch == source.branch_code)
        )
    ):
        raise invalid("Kiểm tra lại đối tác và chi nhánh đối ứng.")
    p = t.partners.c
    match = (p.kiot_code == cmd.kiot) & (p.partner_type == cmd.kind) & (p.partner_code == cmd.code)
    values = dict(
        confirmed_by=actor if cmd.branch else None,
        confirmed_at=func.now() if cmd.branch else None,
        counterpart_branch=cmd.branch or current.branch,
    )
    if db.scalar(select(p.id).where(match)):
        db.execute(update(t.partners).where(match).values(**values))
    else:
        db.execute(
            insert(t.partners).values(
                kiot_code=cmd.kiot,
                partner_type=cmd.kind,
                partner_code=cmd.code,
                partner_name=current.name,
                **values,
            )
        )
    before = current.branch if current.confirmed else "Chưa xác nhận"
    return f"{cmd.kiot} · {cmd.code} · {before} → {cmd.branch or 'Hủy xác nhận'}"


@router.post("/receipt")
def confirmation_receipt(
    cmd: Approval | Revision | Prefix | Confirmation, db: DB, ctx: Current, request: Request
) -> Receipt | None:
    guard(db, ctx, request)
    return begin(db, ctx, cmd)


@router.post("")
def decide(
    cmd: Approval | Revision | Prefix | Confirmation, db: DB, ctx: Current, request: Request
) -> Receipt:
    guard(db, ctx, request)
    if prior := begin(db, ctx, cmd):
        return prior
    run, day, _ = latest(db)
    if cmd.run != run:
        raise stale()
    details: dict[str, object] = {}
    if reasons := blocked(db, day):
        raise ApiError(
            409,
            "BLOCKED",
            f"Bản mới bị chặn ({', '.join(reasons)}). Chưa lưu thay đổi. "
            f"Vẫn dùng báo cáo #{run}, phiên bản quy tắc {latest(db)[2]}. "
            "Kiểm tra nguồn và chạy lại báo cáo trước khi thử lại.",
        )
    active = db.scalars(select(RuleConfigVersion).where(RuleConfigVersion.is_active)).one()
    config = RuleConfig.model_validate(active.config)
    if isinstance(cmd, Prefix):
        table = config.buyer_prefix.get(cmd.branch)
        prefix = clean(cmd.prefix).upper()
        name = clean(cmd.name)
        if (
            table is None
            or not re.fullmatch("[A-Z]{1,10}", prefix)
            or (name and not all(c.isalpha() or c in " -" for c in name))
            or table.get(prefix, "") == name
        ):
            raise invalid("Kiểm tra tiền tố và tên người thu mua.")
        summary = f"{cmd.branch} · {prefix} · {table.get(prefix, 'Trống')} → {name or 'Gỡ bỏ'}"
        if name:
            table[prefix] = name
        else:
            del table[prefix]
        action = "prefix.update"
    elif isinstance(cmd, Confirmation):
        summary = set_partner(db, ctx.user_id, cmd)
        action = "partner.update"
    else:
        if not cmd.preview:
            raise invalid("Cần xem trước phạm vi trước khi xác nhận.")
        impact = forecast(db, cmd)
        if cmd.preview != impact.token:
            raise stale()
        if (
            impact.scope.scope != "code"
            or impact.replaced
            or cmd.group == "G4"
            or isinstance(cmd, Revision)
        ) and not clean(cmd.note):
            raise invalid("Cần ghi lý do thay đổi quy tắc.")
        if cmd.group and impact.accessories and (len(clean(cmd.parent)) < 3 or not clean(cmd.note)):
            raise invalid("Cần xác định sản phẩm mẹ và ghi căn cứ đối chiếu cho phụ kiện.")
        if cmd.group and impact.conflicts:
            raise invalid("C073 · Quy tắc gây xung đột nhóm. Kiểm tra lại tên và phạm vi.")
        if isinstance(cmd, Approval) and not impact.resolved:
            raise invalid("Quy tắc không giải quyết được mã đang chờ. Kiểm tra thứ tự ưu tiên.")
        details = {"impact": impact.model_dump(exclude={"examples"}), "parent": clean(cmd.parent)}
        summary = learn(db, ctx.user_id, cmd, impact)
        action = "group.approve" if isinstance(cmd, Approval) else "group.revise"
    version = (db.scalar(select(func.max(RuleConfigVersion.version))) or 0) + 1
    active.is_active = False
    db.flush()
    db.add(
        RuleConfigVersion(
            version=version,
            config={**config.model_dump(mode="json"), "version": version},
            note=action,
            created_by=ctx.user_id,
            is_active=True,
        )
    )
    db.flush()
    pending = list(db.scalars(select(t.queue.c.id).where(t.queue.c.status == "PENDING")))
    result = rerun(db, day, run, ctx.user_id)
    if result.status != "PUBLISHED":
        raise ApiError(
            409,
            "BLOCKED",
            f"Đối soát bị chặn ({', '.join(sorted(result.failed))}). Đã hoàn tác. Chưa lưu. "
            f"Vẫn dùng báo cáo #{run}, phiên bản quy tắc {active.version}. "
            "Kiểm tra nguồn trước khi thử lại.",
        )
    db.execute(
        update(t.queue)
        .where(t.queue.c.id.in_(pending), t.queue.c.status == "RESOLVED")
        .values(decided_by=ctx.user_id)
    )
    audit(db, request, ctx.user_id, "report.publish", target=result.id, object_type="report")
    return record(
        db,
        request,
        ctx,
        cmd,
        action,
        {**details, "summary": summary, "note": clean(cmd.note), "version": version},
        result.id,
    )
