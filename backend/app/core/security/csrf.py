import secrets

from fastapi import Request, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.errors import error_response
from app.core.security.credentials import digest

SESSION = "__Host-tt-session"
ANONYMOUS = "__Host-tt-nonce"


def set_cookie(response: Response, key: str, value: str, lifetime: int) -> None:
    response.set_cookie(
        key, value, max_age=lifetime, httponly=True, secure=True, samesite="lax", path="/"
    )


def csrf_token(request: Request, response: Response | None = None) -> str | None:
    """Derive a separate token for each session, including the anonymous login form."""
    session = request.cookies.get(SESSION)
    if session:
        return digest("csrf/session/" + session)
    nonce = request.cookies.get(ANONYMOUS)
    if not nonce and response is not None:
        nonce = secrets.token_urlsafe(32)
        set_cookie(response, ANONYMOUS, nonce, 900)
    return digest("csrf/login/" + nonce) if nonce else None


class CsrfMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] not in {"GET", "HEAD", "OPTIONS"}:
            request = Request(scope)
            expected = csrf_token(request)
            supplied = request.headers.get("x-csrf-token", "")
            if (
                not expected
                or not supplied.isascii()
                or not secrets.compare_digest(expected, supplied)
            ):
                await error_response(403, "CSRF", "Phiên xác thực không hợp lệ. Hãy thử lại.")(
                    scope, receive, send
                )
                return
        await self.app(scope, receive, send)
