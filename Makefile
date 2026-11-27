.PHONY: test lint validate

test:
	.venv/bin/pytest -q

lint:
	.venv/bin/ruff check backend/src tests

validate: lint test
