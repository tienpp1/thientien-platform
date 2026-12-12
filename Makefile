.DEFAULT_GOAL := help

COMPOSE := docker compose --env-file infra/.env -f infra/docker-compose.yml
BACKEND := cd backend && uv run --locked
FRONTEND := cd frontend && pnpm

.PHONY: help setup dev dev-backend dev-frontend migrate demo-seed lint lint-backend lint-frontend test test-backend test-frontend e2e api-client backup-test

help:
	@echo setup dev migrate demo-seed lint test e2e api-client backup-test

setup:
	cd backend && uv sync --locked
	$(FRONTEND) install --frozen-lockfile
	uv run --locked --project backend pre-commit install

dev:
	$(COMPOSE) up -d --wait postgres
	@echo worker: chưa làm
	$(MAKE) -j2 dev-backend dev-frontend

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

test-backend:
	$(BACKEND) pytest

test-frontend:
	$(FRONTEND) test

demo-seed e2e api-client backup-test:
	@echo chưa làm
