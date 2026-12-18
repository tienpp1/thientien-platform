"""Private immutable keys under DOCUMENT_ROOT, never original file paths."""

import hashlib
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.errors import ApiError

from .models import Version

MAX_SIZE = 25_000_000
OFFICE = "application/vnd.openxmlformats-officedocument."
MIMES = {
    "pdf": "application/pdf",
    "jpg": "image/jpeg",
    "png": "image/png",
    "docx": OFFICE + "wordprocessingml.document",
    "xlsx": OFFICE + "spreadsheetml.sheet",
    "pptx": OFFICE + "presentationml.presentation",
}


def size(n: int) -> None:
    if n > MAX_SIZE:
        raise ApiError(413, "TOO_LARGE", "Tệp vượt giới hạn 25 MB (25.000.000 byte).")


def validate(name: str, data: bytes) -> tuple[str, str, str]:
    size(len(data))
    name = unquote(name).strip()
    ext = Path(name).suffix[1:].lower()
    if (
        not data
        or ext not in MIMES
        or len(name) > 200
        or re.search(r'[\\/\x00-\x1f\x7f"<>:|?*\u202a-\u202e\u2066-\u2069]', name)
    ):
        raise ApiError(422, "BAD_FILE", "Tệp rỗng, tên hoặc định dạng không hợp lệ.")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "app.modules.mo_chuoi.inspect_file", ext],
            input=data,
            capture_output=True,
            timeout=10,
            env={"PYTHONUTF8": "1"},
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        raise ApiError(
            422,
            "UNREADABLE",
            "Không thể kiểm tra hoặc trích nội dung. "
            "Hãy dùng tệp hợp lệ, không khóa, "
            "không macro hay liên kết ngoài.",
        ) from None
    return name, MIMES[ext], result.stdout.decode()


def unavailable() -> ApiError:
    return ApiError(
        503,
        "FILE_UNAVAILABLE",
        "Không xác minh được tệp. Liên hệ quản trị viên để kiểm tra bản lưu.",
    )


def read(root: Path, v: Version) -> bytes:
    if not v.file_path or not re.fullmatch("[a-f0-9]{32}", v.file_path):
        raise unavailable()
    try:
        with open(
            root / v.file_path, "rb", opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW)
        ) as stream:
            data = stream.read(MAX_SIZE + 1)
    except OSError:
        raise unavailable() from None
    if len(data) != v.size or hashlib.sha256(data).hexdigest() != v.sha256:
        raise unavailable()
    return data


def store(
    root: Path, v: Version, data: bytes, info: tuple[str, str, str], uid: int, at: datetime
) -> Path:
    key = uuid4().hex
    tmp = root / (key + ".tmp")
    final = root / key
    try:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tmp.open("xb") as f:
            os.fchmod(f.fileno(), 0o600)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, final)
        tmp.unlink()
    except OSError:
        tmp.unlink(missing_ok=True)
        raise unavailable() from None
    v.filename, v.mime, v.extracted_text = info
    v.file_path = key
    v.sha256 = hashlib.sha256(data).hexdigest()
    v.size = len(data)
    v.uploaded_by = uid
    v.uploaded_at = at
    return final


def save_upload(
    db: Session,
    root: Path,
    v: Version,
    data: bytes,
    info: tuple[str, str, str],
    uid: int,
    at: datetime,
) -> None:
    from .service import index

    old = v.file_path
    path = store(root, v, data, info, uid, at)
    try:
        index(db, v)
        db.commit()
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    if old and re.fullmatch("[a-f0-9]{32}", old):
        (root / old).unlink(missing_ok=True)
