COMPOSE ?= podman compose

.PHONY: install up down migrate seed index api mcp test lint eval

install:
	python -m pip install -e ".[dev]"

up:
	$(COMPOSE) up -d db

down:
	$(COMPOSE) down

migrate:
	alembic upgrade head

seed:
	python scripts/seed.py

index:
	python scripts/index.py

api:
	uvicorn clearance.api.main:app --reload

mcp:
	python -m clearance.tools.server

test:
	pytest -q

lint:
	ruff check .

eval:
	@echo "Not built yet: see docs/ROADMAP.md, M4 and M8."
