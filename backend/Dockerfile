# Runtime Python của kho, dùng cùng khóa phụ thuộc như lệnh local.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder
WORKDIR /srv/backend
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY app ./app
RUN uv sync --locked --no-dev --no-editable

FROM python:3.12-slim-bookworm
WORKDIR /srv/backend
ENV PATH="/srv/backend/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 DOCUMENT_ROOT=/data/files
COPY --from=builder /srv/backend/.venv .venv
COPY alembic.ini ./
COPY migrations ./migrations
RUN mkdir -p /data/files && chown 10001:10001 /data/files && chmod 0700 /data/files
USER 10001:10001
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
