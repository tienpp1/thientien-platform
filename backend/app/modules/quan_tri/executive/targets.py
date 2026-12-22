"""Word 2.6, 3.9. Versioned branch targets and a separate immutable KPI set."""

import csv
import io
from datetime import date
from hashlib import sha256
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.platform.auth.dependencies import DB, Current

from ..business.changes import Command, begin, invalid, record, stale
from ..business.plans import Budget, Key, Target, grid
from ..business.roster import directory
from ..pipeline import tables as t
from ..rules.normalize import fold
from .annual import SEGMENTS, Plan
from .router import access

router = APIRouter(prefix="/api/executive")


def parse_kpi(
    raw: str,
    month: date,
    branches: dict[str, str],
    rows: list[Budget],
    users: dict[tuple[str, str, str], set[str]],
) -> list[Target]:
    """Accept an unambiguous long or monthly matrix header only, including pasted Excel."""
    reader = csv.reader(io.StringIO(raw), delimiter="\t" if "\t" in raw else ";")
    fields = [fold(x) for x in next(reader, [])]
    code, name, branch, role = "ma nhan vien", "ho ten", "chi nhanh", "nhom"
    period = month.strftime("%Y-%m")
    long = "thang" in fields and "kpi" in fields
    if (
        len(set(fields)) != len(fields)
        or not {branch, role, name}.issubset(fields)
        or (not long and period not in fields)
    ):
        raise invalid("Thiếu cột, trùng cột hoặc sai kỳ. Dùng mẫu dài hoặc ma trận YYYY-MM.")
    results = []
    seen: set[tuple[str, str, str, str]] = set()
    codes = set()
    for index, row in enumerate(reader, 2):
        if not row:
            continue
        if len(row) != len(fields):
            raise invalid(f"Dòng {index} thiếu hoặc thừa cột.")
        obj = dict(zip(fields, (v.strip() for v in row), strict=True))
        b = next((k for k, v in branches.items() if fold(obj[branch]) in (fold(k), fold(v))), "")
        level = {
            "sales": "SELLER",
            "ban hang": "SELLER",
            "thu mua": "BUYER",
            "thu mua cu": "BUYER",
        }.get(fold(obj[role]))
        if not b or not level or (long and obj["thang"] != period):
            raise invalid(f"Dòng {index} sai kỳ, chi nhánh hoặc nhóm chỉ tiêu.")
        raw_value = obj["kpi" if long else period]
        if raw_value and (
            not raw_value.isascii() or not raw_value.isdecimal() or len(raw_value) > 13
        ):
            raise invalid(f"Dòng {index} cần tiền nguyên 0-13 chữ số hoặc để trống.")
        uid = obj.get(code, "")
        by_code = users.get((b, level, uid), set()) if uid else set()
        people = [
            r
            for r in rows
            if (r.branch, r.level) == (b, level)
            and (r.name in by_code if uid else fold(r.name) == fold(obj[name]))
        ]
        if len(people) != 1 or fold(people[0].name) != fold(obj[name]) or people[0].restriction:
            raise invalid(f"Dòng {index} chưa xác minh được người nhận duy nhất tại chi nhánh.")
        person = people[0]
        if person.key in seen or (uid and (b, level, uid) in codes):
            raise invalid(f"Dòng {index} trùng chỉ tiêu.")
        seen.add(person.key)
        codes.add((b, level, uid))
        results.append(
            Target.model_validate(
                {**person.model_dump(include=set(Target.model_fields)), "amount": raw_value or None}
            )
        )
    if not results:
        raise invalid("Bảng chỉ tiêu rỗng.")
    return results


def allocation_notice(rows: list[Target], restricted: set[Key], expected: int) -> str | None:
    """Use the M5 grid's eligibility for headcount, retaining every recorded amount."""
    eligible = [x for x in rows if x.key not in restricted]
    missing = sum(x.amount is None for x in eligible)
    historical = len(rows) - len(eligible)
    amounts = [int(x.amount) for x in rows if x.amount is not None]
    diff = sum(amounts) - expected
    if eligible and not missing and not historical and not diff:
        return None
    parts = [
        f"Chưa giao {missing}/{len(eligible)} người đủ điều kiện"
        if eligible
        else "Chưa có người đã xác minh"
    ]
    if historical:
        parts.append(f"{historical} dòng chỉ đối chiếu, giữ số đã ghi")
    if not amounts:
        parts.append("Chưa đủ kế hoạch để đối chiếu")
    elif diff:
        parts.append(f"Lệch {diff:+,} đ".replace(",", "."))
    else:
        parts.append("Tổng đã nhập khớp")
    return " · ".join(parts)


class Selection(Command):
    month: date
    edition: int
    revision: str
    raw: str = Field(max_length=200000)
    previous: int | None
    confirm: bool = False


class TargetReview(BaseModel):
    id: int | None
    source: str
    rows: list[Target]
    manual: list[Target]
    warnings: list[str]
    confirmed_at: str = ""
    changed: bool = False


def latest(db: Session, month: date) -> dict[str, Any] | None:
    b = t.binding.c
    r = (
        db.execute(select(t.binding).where(b.month == month).order_by(b.id.desc()).limit(1))
        .mappings()
        .first()
    )
    return dict(r) if r else None


def review(db: Session, month: date, revision: str) -> TargetReview | None:
    saved = latest(db, month)
    if not saved:
        return None
    payload = saved["payload"]
    return TargetReview.model_validate(
        {
            **payload["view"],
            "id": saved["id"],
            "confirmed_at": saved["created_at"].isoformat(),
            "changed": revision != payload["revision"],
        }
    )


@router.get("/targets")
def confirmed(db: DB, ctx: Current, request: Request, month: date) -> TargetReview | None:
    branches = access(db, ctx, request)
    return review(db, month, grid(db, branches, month, False).revision)


@router.post("/targets")
def select_targets(command: Selection, db: DB, ctx: Current, request: Request) -> TargetReview:
    names = access(db, ctx, request, True)
    if command.confirm and (prior := begin(db, ctx, command)):
        prior_view = db.execute(select(t.binding).where(t.binding.c.id == prior.change)).one()
        return TargetReview.model_validate(
            {
                **prior_view.payload["view"],
                "id": prior.change,
                "confirmed_at": prior_view.created_at.isoformat(),
            }
        )
    month = command.month
    sheet = grid(db, names, month, False)
    ed = t.edition.c
    r = db.execute(select(t.edition).where(ed.id == command.edition, ed.year == month.year)).first()
    previous = latest(db, month)
    if (
        not r
        or r.archived
        or month.month not in r.payload["covered"]
        or command.revision != sheet.revision
        or command.previous != (previous["id"] if previous else None)
    ):
        raise stale()
    if db.scalar(
        select(ed.archived).where(ed.sync_key == r.sync_key).order_by(ed.revision.desc()).limit(1)
    ):
        raise stale()
    plan = Plan.model_validate(r.payload["plan"])
    manual = [
        Target.model_validate(x.model_dump(include=set(Target.model_fields))) for x in sheet.rows
    ]
    branch_rows = [
        Target(branch=b, segment=seg, level="BRANCH", name="", amount=str(value))
        for b in names
        for seg, value in zip(SEGMENTS, plan.totals(b, month.month), strict=True)
    ]
    people = {v.key: v for v in manual if v.level != "BRANCH"}
    if command.raw.strip():
        aliases: dict[tuple[str, str, str], set[str]] = {}
        for b, level, name, uid, active in directory(db, names):
            if active:
                aliases.setdefault((b, level, str(uid)), set()).add(name)
        for person in parse_kpi(command.raw, month, names, sheet.rows, aliases):
            people[person.key] = person
    warnings = []
    restricted = {row.key for row in sheet.rows if row.restriction}
    for b in names:
        for role, label in [("BUYER", "Thu mua cũ"), ("SELLER", "Bán")]:
            subset = [x for x in people.values() if x.level == role and x.branch == b]
            expected = sum(
                int(x.amount or 0)
                for x in branch_rows
                if x.branch == b
                and (x.segment == "BUY_OLD" if role == "BUYER" else x.segment.startswith("SALE"))
            )
            if notice := allocation_notice(subset, restricted, expected):
                warnings.append(f"{b} · {label} · {notice}")
    source = f"KH {r.year} · V{r.number}.{r.revision}"
    view = TargetReview(
        id=None,
        source=source,
        rows=branch_rows + list(people.values()),
        manual=manual,
        warnings=warnings,
    )
    if command.confirm:
        receipt = record(
            db,
            request,
            ctx,
            command,
            "plan.confirm",
            {"source": source, "month": month.isoformat()},
        )
        view.id = receipt.change
        at = db.scalar(
            insert(t.binding)
            .values(
                id=view.id,
                month=month,
                edition_id=r.id,
                payload={
                    "view": view.model_dump(mode="json"),
                    "revision": sheet.revision,
                    "raw": command.raw,
                    "source_digest": sha256(command.raw.encode()).hexdigest(),
                },
            )
            .returning(t.binding.c.created_at)
        )
        assert at is not None
        view.confirmed_at = at.isoformat()
    return view


def frozen(db: Session, month: date) -> tuple[int, str, list[Target]] | None:
    item = latest(db, month)
    if item is None:
        return None
    data = TargetReview.model_validate(item["payload"]["view"])
    return item["id"], data.source + " · KPI #" + str(item["id"]), data.rows
