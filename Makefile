.PHONY: test lint frontend-build frontend-lint validate

test:
	.venv/bin/pytest -q

lint:
	.venv/bin/ruff check backend/src tests

frontend-lint:
	cd frontend && npm run lint

frontend-build:
	cd frontend && npm run build

validate: lint test frontend-lint frontend-build
