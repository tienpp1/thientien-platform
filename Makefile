.DEFAULT_GOAL := help
export COREPACK_ENABLE_DOWNLOAD_PROMPT := 0

COMPOSE := docker compose --env-file infra/.env -f infra/docker-compose.yml
BACKEND := cd backend && uv run --locked
FRONTEND := cd frontend && pnpm

.PHONY: help setup dev dev-backend dev-frontend migrate demo-seed lint lint-backend lint-frontend test test-backend test-frontend e2e api-client backup-test

help:
	@echo setup dev migrate migrate-test demo-accounts demo-seed demo-documents lint test e2e api-client backup-test

setup:
	cd backend && uv sync --locked
	$(FRONTEND) install --frozen-lockfile
	uv run --locked --project backend pre-commit install

dev:
	$(COMPOSE) up -d --wait postgres
	$(MAKE) -j3 dev-backend dev-frontend worker
.PHONY: worker
worker:
	$(BACKEND) python -m app.worker

dev-backend:
	$(BACKEND) uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload --no-access-log

dev-frontend:
	$(FRONTEND) dev

migrate:
	$(BACKEND) alembic upgrade head

lint: lint-backend lint-frontend

lint-backend:
	$(BACKEND) ruff check .
	$(BACKEND) ruff format --check .
	$(BACKEND) mypy

lint-frontend:
	$(FRONTEND) lint
	$(FRONTEND) typecheck

test: test-backend test-frontend

.PHONY: migrate-test
migrate-test:
	$(BACKEND) alembic -x test upgrade head

test-backend: migrate-test
	$(BACKEND) pytest

test-frontend:
	$(FRONTEND) test

api-client:
	@mkdir -p data
	$(BACKEND) python -c 'import json; from app.main import app; print(json.dumps(app.openapi()))' > ../data/openapi.json
	$(FRONTEND) exec openapi-typescript ../data/openapi.json -o src/lib/schema.ts

.PHONY: demo-accounts
demo-accounts: migrate
	$(BACKEND) python -m app.demo.accounts

e2e:
	$(FRONTEND) exec playwright test

demo-seed:
	$(BACKEND) python -m app.demo.generator --check-mode
	$(MAKE) migrate
	$(BACKEND) python -m app.demo.generator --seed 2026 --from 2026-10-01 --to 2026-12-10
	$(BACKEND) python -m app.demo.library

.PHONY: demo-documents
demo-documents: migrate
	$(BACKEND) python -m app.demo.library

backup-test:
	infra/backup/backup.sh
	infra/backup/restore-test.sh
