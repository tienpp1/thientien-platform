from datetime import date, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.platform.permissions.policy import Role


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("*")
    @classmethod
    def valid_text(cls, value: object) -> object:
        # PostgreSQL text and text[] both reject the zero byte.
        values = value if isinstance(value, list) else [value]
        if any(isinstance(s, str) and "\x00" in s for s in values):
            raise ValueError("Văn bản có ký tự không hợp lệ")
        return value


class DocumentTarget(Input):
    branch: str | None = None
    role: Role | None = None
    user_id: int | None = None
    company: bool = False

    @model_validator(mode="after")
    def explicit(self) -> Self:
        if bool(self.branch or self.role or self.user_id) == self.company:
            raise ValueError("Phải chỉ định đối tượng")
        return self


class FolderInput(Input):
    name: str = Field(min_length=1, max_length=100)
    parent_id: int | None = None
    sort_order: int = Field(ge=0, le=9999)
    id: int | None = None
    revision: int = 0


class Folder(FolderInput):
    id: int


class Draft(Input):
    request_key: UUID
    document_id: int | None = None
    revision: int = 0
    branches: list[str] | None
    category_id: int
    title: str = Field(min_length=1, max_length=180)
    description: str = Field(max_length=3000)
    tags: list[str] = Field(max_length=20)
    owner_user_id: int
    change_note: str = Field(min_length=1, max_length=1000)
    effective_date: date
    must_read: bool
    read_deadline_days: int | None = Field(default=None, ge=1, le=3650)
    targets: list[DocumentTarget] = Field(max_length=200)

    @model_validator(mode="after")
    def validate_fields(self) -> Self:
        if any(not tag or len(tag) > 60 for tag in self.tags) or self.must_read != (
            self.read_deadline_days is not None
        ):
            raise ValueError("Kiểm tra thẻ và hạn đọc")
        return self


class Change(Input):
    revision: int
    targets: list[DocumentTarget] | None = Field(default=None, max_length=200)
    fingerprint: str = ""


class Recipient(BaseModel):
    id: int
    name: str
    branch: str


class Preview(BaseModel):
    people: list[Recipient]
    due_at: datetime | None
    starts_at: datetime
    fingerprint: str
    reread: int


class DirectoryInfo(BaseModel):
    branches: dict[str, str]
    users: dict[int, str]
    folders: list[Folder]
    global_access: bool


class Edition(BaseModel):
    document_id: int
    version_id: int
    version_no: int
    title: str
    description: str
    tags: list[str]
    owner: str
    category_id: int
    category: str
    effective_date: date
    change_note: str
    filename: str
    mime: str
    size: int
    sha256: str
    published_at: datetime | None
    starts_at: datetime | None
    uploaded_at: datetime | None
    uploaded_by: int | None
    indexing: Literal["body", "no_text", "metadata", "empty"]
    must_read: bool
    read_deadline_days: int | None
    opened: bool
    read_at: datetime | None
    due_at: datetime | None
    overdue: bool
    late: bool
    status: Literal["draft", "scheduled", "current", "past", "archived"]


class Managed(Edition):
    revision: int
    branches: list[str] | None
    owner_user_id: int
    targets: list[DocumentTarget]


class Library(BaseModel):
    total: int
    assigned: int
    required: int
    todo: list[Edition]
    items: list[Edition]
    folders: list[Folder]
    tags: list[str]


class ReadingConfirmation(BaseModel):
    read_at: datetime
    late: bool


type Filter = Literal["all", "read", "unread", "late", "overdue", "withdrawn"]


class ReadingPerson(Recipient):
    due_at: datetime | None
    assigned_at: datetime
    opened_at: datetime | None
    read_at: datetime | None
    late: bool
    overdue: bool
    withdrawn: bool


class ReadingReport(BaseModel):
    total: int
    read: int
    unread: int
    late: int
    overdue: int
    withdrawn: int
    people: list[ReadingPerson]
