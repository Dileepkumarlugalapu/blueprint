.PHONY: test lint frontend-lint frontend-build dev-backend dev-frontend validate

test:
	.venv/bin/pytest -q

lint:
	.venv/bin/ruff check backend/src tests

frontend-lint:
	cd frontend && npm run lint

frontend-build:
	cd frontend && npm run build

dev-backend:
	.venv/bin/uvicorn blueprint.api.app:app --host 127.0.0.1 --port 8000

dev-frontend:
	cd frontend && npm run dev -- --host 127.0.0.1 --port 5173

validate: lint test frontend-lint frontend-build
