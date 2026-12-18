"""§11/13. Scope before retrieval. Match each rule as an intersection."""

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.orm import Session, load_only

from app.core.errors import ApiError
from app.platform.models import Branch, Kiot, User, UserScope
from app.platform.permissions.policy import AuthContext, Scope

from ..contracts import DocumentTarget
from ..models import Delivery, Document, Grant, Version

ZONE = ZoneInfo("Asia/Ho_Chi_Minh")


def now() -> datetime:
    return datetime.now(UTC)


def lock(db: Session) -> None:
    db.execute(text("select pg_advisory_xact_lock(hashtext('mo_chuoi.assignments'))"))


def start_of_day(at: datetime) -> datetime:
    return datetime.combine(at.astimezone(ZONE).date(), time.min, ZONE)


def due(start: datetime, days: int | None) -> datetime | None:
    """TODO(verify) ADR-020. Exclusive deadline at local midnight."""
    return start_of_day(start) + timedelta(days=days) if days else None


@dataclass
class Member:
    name: str
    role: str
    branches: set[str]


def permitted(scope: Scope, branches: set[str], kiots: dict[str, str]) -> set[str]:
    allowed = branches if scope.branch_codes is None else branches.intersection(scope.branch_codes)
    if scope.kiot_codes is not None:
        allowed = allowed.intersection(kiots[k] for k in scope.kiot_codes if k in kiots)
    return allowed


class Directory:
    def __init__(self, db: Session, ctx: AuthContext | None = None):
        self.branches = {
            b.code: b.name for b in db.scalars(select(Branch).order_by(Branch.sort_order))
        }
        kiots = {k.code: k.branch_code for k in db.scalars(select(Kiot).where(Kiot.is_active))}
        branches = set(self.branches)
        self.allowed = permitted(ctx.scope, branches, kiots) if ctx else branches
        self.global_access = ctx is None or (
            ctx.scope.branch_codes is None and ctx.scope.kiot_codes is None
        )
        self.members: dict[int, Member] = {}
        rows = db.execute(
            select(User.id, User.full_name, User.role, UserScope)
            .join(UserScope)
            .where(User.status == "active", UserScope.modules.contains(["mo_chuoi"]))
            .order_by(User.id)
        )
        for uid, name, role, scope in rows:
            places = permitted(Scope.model_validate(scope, from_attributes=True), branches, kiots)
            if places:
                self.members[uid] = Member(name, role, places)

    def manages(self, branches: list[str] | None) -> bool:
        if branches is None:
            return self.global_access
        return bool(branches) and set(branches) <= self.allowed

    def people(self) -> dict[int, str]:
        return {
            uid: m.name for uid, m in self.members.items() if self.allowed.intersection(m.branches)
        }

    def match(self, branches: list[str] | None, targets: list[DocumentTarget]) -> dict[int, str]:
        """One person once. Prefer the explicitly matched branch then directory order."""
        bounds = set(self.branches if branches is None else branches)
        result = {}
        for uid, m in self.members.items():
            explicit = set()
            places = set()
            for t in targets:
                if (t.role and m.role != t.role) or (t.user_id is not None and t.user_id != uid):
                    continue
                allowed = bounds & m.branches
                if t.branch:
                    explicit.update(allowed & {t.branch})
                else:
                    places.update(allowed)
            if explicit or places:
                result[uid] = next(b for b in self.branches if b in (explicit or places))
        return result

    def validate(self, branches: list[str] | None, targets: list[DocumentTarget]) -> None:
        if not self.manages(branches):
            raise ApiError(403, "SCOPE", "Phạm vi tài liệu nằm ngoài quyền quản lý.")
        for t in targets:
            if (
                (t.company and branches is not None)
                or (t.branch is not None and t.branch not in (branches or self.branches))
                or (t.user_id is not None and not self.match(branches, [t]))
            ):
                raise ApiError(422, "TARGET", "Đối tượng không phù hợp phạm vi hoặc đã đổi quyền.")


def targets_for(db: Session, v: Version) -> list[DocumentTarget]:
    return [
        DocumentTarget.model_validate(g, from_attributes=True)
        for g in db.scalars(select(Grant).where(Grant.version_id == v.id).order_by(Grant.id))
    ]


def update_targets(db: Session, v: Version, targets: list[DocumentTarget]) -> None:
    for g in db.scalars(select(Grant).where(Grant.version_id == v.id)):
        db.delete(g)
    db.add_all(Grant(version_id=v.id, **t.model_dump()) for t in targets)
    db.flush()


def refresh(db: Session, at: datetime, directory: Directory | None = None) -> None:
    """Called under the transaction lock, also around account mutations.
    Freeze the last audience at supersession. Never rebuild historical cohorts.
    """
    db.flush()
    rows = db.execute(
        select(Version, Document)
        .join(Document)
        .where(
            Version.starts_at <= at,
            Document.archived_at.is_(None),
            Version.ends_at.is_(None) | (Version.ends_at > at),
        )
        .options(
            load_only(
                Version.id, Version.starts_at, Version.assigned_at, Version.read_deadline_days
            )
        )
    ).all()
    if not rows:
        return
    directory = directory or Directory(db)
    live: dict[int, dict[int, Delivery]] = {}
    ends = {
        v.id: v.ends_at
        for v in db.scalars(
            select(Version)
            .where(Version.ends_at <= at)
            .options(load_only(Version.id, Version.ends_at))
        )
    }
    for item in db.scalars(select(Delivery).where(Delivery.ended_at.is_(None))):
        if item.version_id in ends:
            item.ended_at = ends[item.version_id]
        else:
            live.setdefault(item.version_id, {})[item.user_id] = item
    grants: dict[int, list[DocumentTarget]] = {}
    for g in db.scalars(select(Grant).where(Grant.version_id.in_([v.id for v, _ in rows]))):
        grants.setdefault(g.version_id, []).append(
            DocumentTarget.model_validate(g, from_attributes=True)
        )
    additions = []
    for v, d in rows:
        assigned = at if v.assigned_at else v.starts_at
        assert assigned
        if not v.assigned_at:
            v.assigned_at = assigned
        matches = directory.match(d.branches, grants.get(v.id, []))
        existing = live.get(v.id, {})
        for uid, item in existing.items():
            if matches.get(uid) != item.branch:
                item.ended_at = at
                item.withdrawn = True
        for uid, branch in matches.items():
            old = existing.get(uid)
            if old and not old.ended_at:
                continue
            # A change of reporting branch alone does not reset the obligation.
            additions.append(
                Delivery(
                    version_id=v.id,
                    user_id=uid,
                    branch=branch,
                    assigned_at=old.assigned_at if old else assigned,
                    due_at=old.due_at if old else due(assigned, v.read_deadline_days),
                    opened_at=old.opened_at if old else None,
                )
            )
    db.flush()
    db.add_all(additions)
    db.flush()


def account_change(db: Session) -> None:
    lock(db)
    refresh(db, now())
