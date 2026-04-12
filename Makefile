.PHONY: dev format lint test check

dev:
	uv run uvicorn app.main:app --reload

format:
	uv run ruff format .
	uv run ruff check --fix .

lint:
	uv run ruff format --check .
	uv run ruff check .

test:
	uv run pytest tests/ -v

check: lint test
