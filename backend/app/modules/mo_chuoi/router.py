"""M7. One access boundary for library, file delivery and administration."""

import unicodedata
from collections.abc import Iterable
from typing import Annotated, Literal, NoReturn
from urllib.parse import quote

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy import Row, Select, and_, func, select
from starlette.concurrency import run_in_threadpool

from app.core.errors import ApiError
from app.platform.audit.log import audit
from app.platform.auth.dependencies import DB, Current, load_context, require
from app.platform.models import User

from . import files
from . import service as s
from .access import policy
from .contracts import (
    Change,
    DirectoryInfo,
    Draft,
    Edition,
    Filter,
    Folder,
    FolderInput,
    Input,
    Library,
    Managed,
    Preview,
    ReadingConfirmation,
    ReadingReport,
)
from .models import Category, Delivery, Document, Read, Version

router = APIRouter(prefix="/api/documents", tags=["mo_chuoi"])


class Access:
    def __init__(self, db: DB, ctx: Current, request: Request):
        self.db, self.ctx, self.request = db, ctx, request
        self.root = request.app.state.config.document_root
        require(db, request, ctx, "mo_chuoi")
        self.check()

    def check(self) -> None:
        policy.lock(self.db)
        self.db.expire_all()
        user = self.db.get(User, self.ctx.user_id)
        if not user or user.status != "active" or load_context(self.db, user) != self.ctx:
            self.denied()
        self.directory = policy.Directory(self.db, self.ctx)
        if not self.directory.allowed:
            self.denied()
        self.at = policy.now()
        policy.refresh(self.db, self.at, self.directory)

    def log(self, action: str, version: Version | None = None, result: str = "ok") -> None:
        audit(
            self.db,
            self.request,
            self.ctx.user_id,
            "document." + action,
            object_type="document_version",
            target=version.id if version else self.request.path_params.get("vid"),
            document_id=version.document_id if version else self.request.path_params.get("did"),
            result=result,
        )

    def denied(self) -> NoReturn:
        self.log("access", result="denied")
        self.db.commit()
        raise ApiError(
            404, "NOT_FOUND", "Không tìm thấy tài liệu được phép xem. Hãy mở lại bản hiện hành."
        )

    def admin(self) -> None:
        require(self.db, self.request, self.ctx, "mo_chuoi", "manage_documents")

    def document(self, did: int) -> Document:
        self.admin()
        doc = self.db.get(Document, did)
        if doc is None or not self.directory.manages(doc.branches):
            self.denied()
        return doc

    def pair(self, did: int, vid: int) -> tuple[Document, Version]:
        d = self.document(did)
        v = self.db.scalar(select(Version).where(Version.document_id == did, Version.id == vid))
        if v is None:
            self.denied()
        return d, v

    def reader(
        self, did: int, vid: int | None = None
    ) -> tuple[Document, Version, Delivery, Read | None]:
        row = self.db.execute(reader_query(self).where(Document.id == did)).one_or_none()
        if not row:
            self.denied()
        d, v, a, r, _, _ = row
        if vid is not None and vid != v.id:
            prior = self.db.scalar(
                select(Delivery.id)
                .join(Version)
                .where(
                    Version.document_id == did,
                    Delivery.version_id == vid,
                    Delivery.user_id == self.ctx.user_id,
                    Delivery.opened_at.is_not(None),
                )
            )
            if not prior:
                self.denied()
            self.log("stale", result="denied")
            self.db.commit()
            raise s.conflict()
        return d, v, a, r


AccessDep = Annotated[Access, Depends(Access)]


type Record = tuple[Document, Version, Delivery, Read, str, str]


def reader_query(a: Access) -> Select[Record]:
    return (
        select(Document, Version, Delivery, Read, Category.name, User.full_name)
        .select_from(Delivery)
        .join(Version, Version.id == Delivery.version_id)
        .join(Document, Document.id == Version.document_id)
        .join(Category, Category.id == Version.category_id)
        .join(User, User.id == Version.owner_user_id)
        .outerjoin(Read, and_(Read.version_id == Version.id, Read.user_id == Delivery.user_id))
        .where(
            Delivery.user_id == a.ctx.user_id,
            Delivery.ended_at.is_(None),
            Document.archived_at.is_(None),
            Version.starts_at <= a.at,
            Version.ends_at.is_(None) | (Version.ends_at > a.at),
        )
    )


def folders(db: DB) -> list[Folder]:
    return [
        Folder.model_validate(c, from_attributes=True)
        for c in db.scalars(select(Category).order_by(Category.sort_order, Category.id))
    ]


@router.get("")
def library(
    a: AccessDep,
    q: str = Query("", max_length=200),
    category: int | None = None,
    tag: str = "",
    kind: Literal["all", "required", "optional"] = "all",
    status: Literal["all", "read", "unread", "overdue"] = "all",
    page: int = Query(1, ge=1, le=100000),
    size: int = Query(12, ge=1, le=50),
) -> Library:
    if chr(0) in q or chr(0) in tag:
        raise ApiError(422, "QUERY", "Từ khóa không hợp lệ.")
    base = reader_query(a)
    db = a.db
    tags: set[str] = set()
    visible = set()
    assigned = 0
    for cid, labels in db.execute(base.with_only_columns(Version.category_id, Version.tags)):
        assigned += 1
        visible.add(cid)
        tags.update(labels)
    tree = folders(db)
    by_id = {c.id: c for c in tree}
    for cid in list(visible):
        while parent := by_id[cid].parent_id:
            visible.add(parent)
            cid = parent
    query = base
    if category is not None:
        allowed = {category}
        while more := {c.id for c in tree if c.parent_id in allowed} - allowed:
            allowed.update(more)
        query = query.where(Version.category_id.in_(allowed))
    if tag:
        query = query.where(Version.tags.contains([tag]))
    if q.strip():
        query = query.where(
            Version.search_vector.op("@@")(
                func.plainto_tsquery(
                    "simple", func.unaccent(unicodedata.normalize("NFC", q.strip()))
                )
            )
        )
    if kind != "all":
        query = query.where(Version.must_read == (kind == "required"))
    todo = Version.must_read & Read.read_at.is_(None)
    if status == "read":
        query = query.where(Read.read_at.is_not(None))
    if status in ("unread", "overdue"):
        query = query.where(todo)
        if status == "overdue":
            query = query.where(Delivery.due_at <= a.at)

    def render(rows: Iterable[Row[Record]]) -> list[Edition]:
        return [s.edition(d, v, a.at, cat, name, item, r) for d, v, item, r, cat, name in rows]

    tasks = base.where(todo)
    result = Library(
        total=db.scalar(query.with_only_columns(func.count(Version.id))) or 0,
        assigned=assigned,
        required=db.scalar(tasks.with_only_columns(func.count(Version.id))) or 0,
        todo=render(db.execute(tasks.order_by(Delivery.due_at, Version.id).limit(5))),
        items=render(
            db.execute(
                query.order_by(Version.starts_at.desc(), Version.id.desc())
                .limit(size)
                .offset((page - 1) * size)
            )
        ),
        folders=[c for c in tree if c.id in visible],
        tags=sorted(tags),
    )
    a.log("list")
    return result


@router.get("/manage/directory")
def directory(a: AccessDep) -> DirectoryInfo:
    a.admin()
    directory = a.directory
    a.log("directory")
    return DirectoryInfo(
        branches={k: v for k, v in directory.branches.items() if k in directory.allowed},
        users=directory.people(),
        folders=folders(a.db),
        global_access=directory.global_access,
    )


@router.post("/manage/categories")
def save_folder(a: AccessDep, body: FolderInput) -> Folder:
    a.admin()
    if not a.directory.global_access:
        a.denied()
    db = a.db
    parent = body.parent_id
    while parent is not None:
        item = db.get(Category, parent)
        if not item or parent == body.id:
            raise ApiError(422, "TREE", "Danh mục cha không hợp lệ hoặc tạo vòng lặp.")
        parent = item.parent_id
    if body.id is not None:
        c = db.get(Category, body.id)
        if not c or c.revision != body.revision:
            raise s.conflict()
        c.revision += 1
    else:
        c = Category()
        db.add(c)
    c.name, c.parent_id, c.sort_order = body.name, body.parent_id, body.sort_order
    db.flush()
    audit(
        db, a.request, a.ctx.user_id, "document.category", object_type="doc_category", target=c.id
    )
    return Folder.model_validate(c, from_attributes=True)


@router.get("/manage")
def management(a: AccessDep, document_id: int | None = None) -> list[Managed]:
    a.admin()
    q = (
        select(Document, Version)
        .join(Version)
        .order_by(Document.id.desc(), Version.version_no.desc())
    )
    if not a.directory.global_access:
        q = q.where(
            Document.branches.contained_by(sorted(a.directory.allowed)),
            func.cardinality(Document.branches) > 0,
        )
    if document_id is not None:
        a.document(document_id)
        q = q.where(Document.id == document_id)
    a.log("history")
    return [s.managed(a.db, d, v, a.at) for d, v in a.db.execute(q)]


@router.post("/manage/draft")
def save(a: AccessDep, body: Draft) -> Managed:
    a.admin()
    doc = a.document(body.document_id) if body.document_id is not None else None
    d, v = s.edit(a.db, a.directory, body, doc, a.at)
    a.log("draft", v)
    return s.managed(a.db, d, v, a.at)


BINARY = {
    "requestBody": {
        "required": True,
        "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
    }
}


@router.put("/manage/{did}/{vid}/file", openapi_extra=BINARY)
async def upload(
    a: AccessDep,
    did: int,
    vid: int,
    revision: int,
    filename: Annotated[str, Header(alias="X-File-Name")],
) -> Managed:
    def verify() -> tuple[Document, Version]:
        d, v = a.pair(did, vid)
        if v.published_at or d.archived_at or d.revision != revision:
            raise s.conflict()
        return d, v

    await run_in_threadpool(verify)
    if (
        a.request.headers.get("content-type", "").split(";")[0].strip().lower()
        != "application/octet-stream"
    ):
        raise ApiError(415, "MEDIA_TYPE", "Vui lòng tải tệp qua biểu mẫu đính kèm.")
    # Do not hold the transaction or advisory lock while receiving and parsing.
    await run_in_threadpool(a.db.commit)
    stream = bytearray()
    async for chunk in a.request.stream():
        files.size(len(stream) + len(chunk))
        stream.extend(chunk)
    data = bytes(stream)
    info = await run_in_threadpool(files.validate, filename, data)

    def commit() -> Managed:
        from app.platform.auth.dependencies import current_user

        a.ctx = current_user(a.db, a.request)
        a.check()
        d, v = verify()
        d.revision += 1
        a.log("upload", v)
        files.save_upload(a.db, a.root, v, data, info, a.ctx.user_id, a.at)
        return s.managed(a.db, d, v, a.at)

    return await run_in_threadpool(commit)


@router.post("/manage/{did}/{vid}/preview")
def preview(a: AccessDep, did: int, vid: int, body: Change) -> Preview:
    d, v = a.pair(did, vid)
    a.log("preview", v)
    return s.plan(a.db, a.directory, d, v, body, a.at, a.root)


@router.post("/manage/{did}/{vid}/publish")
def publish(a: AccessDep, did: int, vid: int, body: Change) -> Managed:
    d, v = a.pair(did, vid)
    s.release(a.db, a.directory, d, v, body, a.at, a.root)
    a.log("publish" if body.targets is None else "targets", v)
    return s.managed(a.db, d, v, a.at)


@router.post("/manage/{did}/archive", status_code=204)
def archive(a: AccessDep, did: int, revision: int) -> None:
    d = a.document(did)
    s.archive(a.db, d, revision, a.at)
    a.log(
        "archive",
        a.db.scalar(
            select(Version).where(Version.document_id == did).order_by(Version.version_no.desc())
        ),
    )


@router.get("/manage/{did}/{vid}/progress")
def progress(
    a: AccessDep, did: int, vid: int, branch: str | None = None, show: Filter = "all"
) -> ReadingReport:
    _, v = a.pair(did, vid)
    if branch is not None and branch not in a.directory.allowed:
        a.denied()
    a.log("progress", v)
    return s.report(a.db, v, a.at, branch, show)


@router.get("/{did}")
def detail(a: AccessDep, did: int) -> Edition:
    d, v, item, r = a.reader(did)
    cat = a.db.get(Category, v.category_id)
    user = a.db.get(User, v.owner_user_id)
    assert cat and user
    a.log("view", v)
    return s.edition(d, v, a.at, cat.name, user.full_name, item, r)


@router.get("/{did}/{vid}/file", response_class=Response)
def content(
    a: AccessDep, did: int, vid: int, manage: bool = False, inline: bool = False
) -> Response:
    if manage:
        _, v = a.pair(did, vid)
    else:
        _, v, item, _ = a.reader(did, vid)
    try:
        data = files.read(a.root, v)
    except ApiError:
        a.log("download", v, result="unavailable")
        a.db.commit()
        raise
    view = inline and v.mime in ("image/jpeg", "image/png", "application/pdf")
    disposition = "inline" if view else "attachment"
    if not manage and not item.opened_at:
        item.opened_at = a.at
    a.log("open" if view else "download", v)
    return Response(
        data,
        media_type=v.mime,
        headers={
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(v.filename, safe='')}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'; sandbox",
            "Cross-Origin-Resource-Policy": "same-origin",
        },
    )


@router.post("/{did}/{vid}/confirm")
def confirm(a: AccessDep, did: int, vid: int, body: Input | None = None) -> ReadingConfirmation:
    _, v, item, r = a.reader(did, vid)
    if not r:
        if not item.opened_at:
            raise ApiError(409, "NOT_OPENED", "Hãy mở hoặc tải tệp của phiên bản này trước.")
        files.read(a.root, v)
        r = Read(
            document_id=did,
            version_id=vid,
            user_id=a.ctx.user_id,
            read_at=a.at,
            late=bool(item.due_at and a.at >= item.due_at),
        )
        a.db.add(r)
        a.log("confirm", v)
    else:
        a.log("confirm_repeat", v)
    return ReadingConfirmation(read_at=r.read_at.astimezone(policy.ZONE), late=r.late)
