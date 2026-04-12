.PHONY: dev format lint test check help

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

help:
	@echo "Available targets:"
	@echo "  make dev      Start the dev server with auto-reload"
	@echo "  make format   Auto-format and auto-fix lint issues"
	@echo "  make lint     Check formatting and lint (no changes)"
	@echo "  make test     Run tests"
	@echo "  make check    Run lint + test"
	@echo "  make help     Show this help"
