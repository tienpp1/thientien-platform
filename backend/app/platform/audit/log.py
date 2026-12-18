from fastapi import Request
from sqlalchemy.orm import Session

from app.platform.models import AuditLog


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def audit(
    db: Session,
    request: Request,
    user_id: int | None,
    action: str,
    *,
    target: int | None = None,
    result: str = "ok",
    object_type: str = "user",
    document_id: int | None = None,
) -> None:
    """Không đưa nội dung request, tên, token hoặc tham số URL vào nhật ký."""
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            result=result,
            object_type=object_type,
            object_id=str(target) if target is not None else None,
            ip=client_ip(request),
            detail={
                "request_id": request.state.request_id,
                **({"document_id": str(document_id)} if document_id else {}),
            },
        )
    )
