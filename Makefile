.PHONY: dev format lint test check help docker-build docker-up docker-down docker-logs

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
	@echo "  make help           Show this help"
