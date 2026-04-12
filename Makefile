.PHONY: dev format lint test check help docker-build docker-up docker-down docker-logs docs docs-build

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

docker-build:
	docker build -t schakel .

docker-up:
	docker compose up -d

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f schakel

docs:
	uv run mkdocs serve

docs-build:
	uv run mkdocs build --strict

help:
	@echo "Available targets:"
	@echo "  make dev            Start the dev server with auto-reload"
	@echo "  make format         Auto-format and auto-fix lint issues"
	@echo "  make lint           Check formatting and lint (no changes)"
	@echo "  make test           Run tests"
	@echo "  make check          Run lint + test"
	@echo "  make docker-build   Build the Docker image"
	@echo "  make docker-up      Start containers in background"
	@echo "  make docker-down    Stop containers"
	@echo "  make docker-logs    Tail Schakel container logs"
	@echo "  make docs           Serve docs locally at http://127.0.0.1:8001"
	@echo "  make docs-build     Build static docs site (strict mode)"
	@echo "  make help           Show this help"
