# Runtime Python của kho, dùng cùng khóa phụ thuộc như lệnh local.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim@sha256:e5b65587bce7de595f299855d7385fe7fca39b8a74baa261ba1b7147afa78e58 AS builder
WORKDIR /srv/backend
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY app ./app
RUN uv sync --locked --no-dev --no-editable

FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
WORKDIR /srv/backend
ENV PATH="/srv/backend/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 DOCUMENT_ROOT=/data/files
COPY --from=builder /srv/backend/.venv .venv
COPY --chown=10001:10001 alembic.ini ./
COPY --chown=10001:10001 migrations ./migrations
RUN mkdir -p /data/files && chown 10001:10001 /data/files && chmod 0700 /data/files
ARG REVISION
LABEL org.opencontainers.image.revision=$REVISION
USER 10001:10001
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-access-log","--proxy-headers"]
