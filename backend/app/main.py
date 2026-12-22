from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.core.config import VERSION, Settings
from app.core.db import create_db_engine, ping_db
from app.core.errors import ApiError, error_response
from app.core.logging import RequestLoggingMiddleware
from app.core.security.csrf import CsrfMiddleware
from app.modules.mo_chuoi.roadmap import router as roadmap
from app.modules.mo_chuoi.router import router as documents
from app.modules.quan_tri.ai.router import router as assistant
from app.modules.quan_tri.business import decisions, plans, products
from app.modules.quan_tri.executive import closing, exports, targets
from app.modules.quan_tri.executive.router import router as executive
from app.modules.quan_tri.router import router as report_router
from app.platform.auth.router import router as auth_router
from app.platform.jobs.operations import router as operations
from app.platform.users.router import router as users_router


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    db: Literal["ok", "unavailable", "unconfigured"]


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(config)
        application.state.db_engine = engine
        try:
            yield
        finally:
            if engine is not None:
                engine.dispose()

    application = FastAPI(title="Thiên Tiến", version=VERSION, lifespan=lifespan)
    application.state.config = config
    application.add_middleware(CsrfMiddleware)
    application.add_middleware(RequestLoggingMiddleware)
    application.include_router(auth_router)
    application.include_router(operations)
    application.include_router(documents)
    application.include_router(roadmap)
    application.include_router(assistant)
    application.include_router(users_router)
    application.include_router(report_router)
    application.include_router(executive)
    application.include_router(targets.router)
    application.include_router(exports.router)
    application.include_router(closing.router)
    application.include_router(plans.router)
    application.include_router(products.router)
    application.include_router(decisions.router)

    @application.exception_handler(ApiError)
    async def api_error(_request: Request, exc: ApiError) -> Response:
        return error_response(exc.status, exc.code, exc.message)

    @application.exception_handler(HTTPException)
    async def handle_http_error(_request: Request, exc: HTTPException) -> Response:
        if exc.status_code == 404:
            return error_response(404, "NOT_FOUND", "Không tìm thấy tài nguyên.")
        return error_response(exc.status_code, "HTTP_ERROR", "Yêu cầu không thể thực hiện.")

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, _exc: RequestValidationError) -> Response:
        return error_response(422, "INVALID_REQUEST", "Dữ liệu gửi lên không hợp lệ.")

    @application.get(
        "/health",
        responses={503: {"model": HealthResponse, "description": "PostgreSQL chưa sẵn sàng"}},
    )
    def health(request: Request, response: Response) -> HealthResponse:
        engine = request.app.state.db_engine
        response.headers["Cache-Control"] = "no-store"
        if engine is None:
            response.status_code = 503
            return HealthResponse(status="degraded", version=VERSION, db="unconfigured")
        try:
            ping_db(engine)
        except SQLAlchemyError:
            response.status_code = 503
            return HealthResponse(status="degraded", version=VERSION, db="unavailable")
        return HealthResponse(status="ok", version=VERSION, db="ok")

    return application


app = create_app()
