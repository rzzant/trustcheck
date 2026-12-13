.PHONY: up down build logs migrate test-unit test-integration test-security test-all lint typecheck

COMPOSE := docker-compose

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

build:
	$(COMPOSE) build

logs:
	$(COMPOSE) logs -f api worker

migrate:
	$(COMPOSE) exec -T api alembic upgrade head

migrate-down:
	$(COMPOSE) exec -T api alembic downgrade base

test-unit:
	$(COMPOSE) exec -T api pytest tests/unit -v

test-integration:
	$(COMPOSE) exec -T api pytest tests/integration -v

test-security:
	$(COMPOSE) exec -T api pytest tests/security -v

test-all:
	$(COMPOSE) exec -T api pytest -v --cov=app --cov-report=term-missing

lint:
	$(COMPOSE) exec -T api ruff check app tests
	$(COMPOSE) exec -T api ruff format --check app tests

typecheck:
	$(COMPOSE) exec -T api mypy app
