"""Document lifecycle, rendered metadata, independent version audiences."""

import hashlib
import json
from datetime import datetime, time
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.platform.models import User

from . import files
from .access.policy import ZONE, Directory, due, refresh, targets_for, update_targets
from .contracts import (
    Change,
    Draft,
    Edition,
    Filter,
    Managed,
    Preview,
    ReadingPerson,
    ReadingReport,
    Recipient,
)
from .models import Category, Delivery, Document, Read, Version


def conflict() -> ApiError:
    return ApiError(
        409, "STALE", "Tài liệu hoặc người nhận đã thay đổi. Mở lại bản mới nhất để kiểm tra."
    )


def index(db: Session, v: Version) -> None:
    import unicodedata

    value = unicodedata.normalize(
        "NFC", " ".join([v.title, v.description, *v.tags, v.extracted_text])
    )
    db.flush()
    db.execute(
        update(Version)
        .where(Version.id == v.id)
        .values(search_vector=func.to_tsvector("simple", func.unaccent(value)))
        .execution_options(synchronize_session=False)
    )


def state(d: Document, v: Version, at: datetime) -> str:
    if d.archived_at:
        return "archived"
    if not v.starts_at:
        return "draft"
    if v.starts_at > at:
        return "scheduled"
    return "past" if v.ends_at and v.ends_at <= at else "current"


def edition(
    d: Document,
    v: Version,
    at: datetime,
    category: str,
    owner: str,
    delivery: Delivery | None = None,
    read: Read | None = None,
) -> Edition:
    deadline = delivery.due_at if delivery else None
    indexing = (
        "empty"
        if not v.filename
        else "body"
        if v.extracted_text
        else "no_text"
        if v.filename.lower().endswith((".docx", ".pdf"))
        else "metadata"
    )
    return Edition.model_validate(
        dict(
            document_id=d.id,
            version_id=v.id,
            version_no=v.version_no,
            title=v.title,
            description=v.description,
            tags=v.tags,
            owner=owner,
            category_id=v.category_id,
            category=category,
            effective_date=v.effective_date,
            change_note=v.change_note,
            filename=v.filename,
            mime=v.mime,
            size=v.size,
            sha256=v.sha256,
            published_at=v.published_at,
            starts_at=v.starts_at,
            uploaded_at=v.uploaded_at,
            uploaded_by=v.uploaded_by,
            indexing=indexing,
            must_read=v.must_read,
            read_deadline_days=v.read_deadline_days,
            opened=bool(delivery and delivery.opened_at),
            read_at=read.read_at if read else None,
            due_at=deadline,
            overdue=bool(deadline and at >= deadline and not read),
            late=bool(read and read.late),
            status=state(d, v, at),
        )
    )


def managed(db: Session, d: Document, v: Version, at: datetime) -> Managed:
    folder = db.get(Category, v.category_id)
    owner = db.get(User, v.owner_user_id)
    assert folder and owner
    return Managed(
        **edition(d, v, at, folder.name, owner.full_name).model_dump(),
        revision=d.revision,
        owner_user_id=v.owner_user_id,
        branches=d.branches,
        targets=targets_for(db, v),
    )


def edit(
    db: Session, directory: Directory, body: Draft, d: Document | None, at: datetime
) -> tuple[Document, Version]:
    directory.validate(body.branches, body.targets)
    if not db.get(Category, body.category_id) or body.owner_user_id not in directory.people():
        raise ApiError(422, "DETAILS", "Kiểm tra danh mục và người phụ trách.")
    if d is None:
        if (
            body.document_id
            or body.revision
            or db.scalar(select(Document.id).where(Document.request_key == body.request_key))
        ):
            raise conflict()
        d = Document(request_key=body.request_key, branches=body.branches)
        db.add(d)
        db.flush()
    else:
        if d.archived_at or d.revision != body.revision or d.branches != body.branches:
            raise conflict()
        d.revision += 1
    last = db.scalar(
        select(Version)
        .where(Version.document_id == d.id)
        .order_by(Version.version_no.desc())
        .limit(1)
    )
    if last and last.starts_at and last.starts_at > at:
        raise ApiError(409, "SCHEDULED", "Đã có phiên bản chờ hiệu lực.")
    if last and not last.starts_at:
        v = last
    else:
        v = Version(document_id=d.id, version_no=last.version_no + 1 if last else 1)
        db.add(v)
    for k, value in body.model_dump(
        exclude={"document_id", "request_key", "branches", "targets", "revision"}
    ).items():
        setattr(v, k, value)
    db.flush()
    update_targets(db, v, body.targets)
    index(db, v)
    return d, v


def plan(
    db: Session,
    directory: Directory,
    d: Document,
    v: Version,
    body: Change,
    at: datetime,
    root: Path,
) -> Preview:
    changing = body.targets is not None
    if (
        d.archived_at
        or d.revision != body.revision
        or (changing and state(d, v, at) not in ("current", "scheduled"))
        or (not changing and v.starts_at)
    ):
        raise conflict()
    targets = body.targets if body.targets is not None else targets_for(db, v)
    directory.validate(d.branches, targets)
    matches = directory.match(d.branches, targets)
    if not changing:
        if not v.file_path or not matches:
            raise ApiError(422, "INCOMPLETE", "Cần có tệp và ít nhất một người nhận hợp lệ.")
        files.read(root, v)
    start = max(at, datetime.combine(v.effective_date, time.min, ZONE))
    people = [
        Recipient(id=uid, name=directory.members[uid].name, branch=branch)
        for uid, branch in matches.items()
    ]
    reread = 0
    if not changing and v.version_no > 1:
        reread = (
            db.scalar(
                select(func.count(func.distinct(Read.user_id))).where(
                    Read.document_id == d.id, Read.user_id.in_(matches.keys())
                )
            )
            or 0
        )
    fingerprint = hashlib.sha256(
        json.dumps(
            [
                d.id,
                v.id,
                d.revision,
                start.astimezone(ZONE).date().isoformat(),
                changing,
                [t.model_dump() for t in targets],
                [p.model_dump() for p in people],
                reread,
                state(d, v, at),
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()
    return Preview(
        people=people,
        starts_at=start,
        due_at=due(start, v.read_deadline_days),
        fingerprint=fingerprint,
        reread=reread,
    )


def release(
    db: Session,
    directory: Directory,
    d: Document,
    v: Version,
    body: Change,
    at: datetime,
    root: Path,
) -> None:
    preview = plan(db, directory, d, v, body, at, root)
    if preview.fingerprint != body.fingerprint:
        raise conflict()
    if body.targets is not None:
        update_targets(db, v, body.targets)
    else:
        previous = db.scalar(
            select(Version).where(
                Version.document_id == d.id,
                Version.starts_at.is_not(None),
                Version.ends_at.is_(None),
            )
        )
        if previous:
            previous.ends_at = preview.starts_at
        v.published_at = at
        v.starts_at = preview.starts_at
    d.revision += 1
    refresh(db, at, directory)


def archive(db: Session, d: Document, revision: int, at: datetime) -> None:
    if d.archived_at or d.revision != revision:
        raise conflict()
    d.revision += 1
    d.archived_at = at
    db.execute(
        update(Delivery)
        .where(
            Delivery.version_id.in_(select(Version.id).where(Version.document_id == d.id)),
            Delivery.ended_at.is_(None),
        )
        .values(ended_at=at, withdrawn=True)
    )


def report(
    db: Session, v: Version, at: datetime, branch: str | None, show: Filter
) -> ReadingReport:
    # Freeze the denominator and overdue status at the end of this edition.
    until = min(at, v.ends_at) if v.ends_at else at
    query = (
        select(Delivery, User.full_name, Read)
        .join(User, User.id == Delivery.user_id)
        .outerjoin(
            Read, (Read.version_id == Delivery.version_id) & (Read.user_id == Delivery.user_id)
        )
        .where(Delivery.version_id == v.id)
    )
    people: dict[int, ReadingPerson] = {}
    for a, name, r in db.execute(query.order_by(Delivery.id)):
        people[a.user_id] = ReadingPerson(
            id=a.user_id,
            name=name,
            branch=a.branch,
            assigned_at=a.assigned_at,
            due_at=a.due_at,
            opened_at=a.opened_at,
            read_at=r.read_at if r else None,
            late=bool(r and r.late),
            overdue=bool(not r and a.due_at and a.due_at <= until and not a.withdrawn),
            withdrawn=a.withdrawn,
        )
    buckets: dict[str, list[ReadingPerson]] = {
        key: [] for key in ("all", "read", "unread", "late", "overdue", "withdrawn")
    }
    for person in people.values():
        if branch and person.branch != branch:
            continue
        if person.withdrawn:
            buckets["withdrawn"].append(person)
        elif v.must_read:
            buckets["all"].append(person)
            buckets["read" if person.read_at else "unread"].append(person)
            if person.late:
                buckets["late"].append(person)
            if person.overdue:
                buckets["overdue"].append(person)
    return ReadingReport(
        total=len(buckets["all"]),
        read=len(buckets["read"]),
        unread=len(buckets["unread"]),
        late=len(buckets["late"]),
        overdue=len(buckets["overdue"]),
        withdrawn=len(buckets["withdrawn"]),
        people=buckets[show],
    )
