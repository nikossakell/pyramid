.PHONY: help krikri dev up down logs test test-unit test-integration test-postgres lint format \
        db-up db-down db-reset migrate migration food-tables seed apply-withdrawals staff-create staff-reset-totp staff-disable staff-list smoke models rag frontend build-frontend check-ephemeral deploy clean

COMPOSE      := docker compose
COMPOSE_PROD := docker compose -f docker-compose.yml -f docker-compose.prod.yml
COMPOSE_DEV  := docker compose -f docker-compose.dev.yml

# Local development: backend from the venv, PostgreSQL from docker-compose.dev.yml (127.0.0.1 only).
PY               ?= $(CURDIR)/venv/bin/python
DEV_DB_PASSWORD  ?= $(or $(PYRAMID_DEV_DB_PASSWORD),pyramid_dev)
DEV_DB_PORT      ?= $(or $(PYRAMID_DEV_DB_PORT),5432)
DEV_DATABASE_URL ?= postgresql+psycopg://pyramid:$(DEV_DB_PASSWORD)@127.0.0.1:$(DEV_DB_PORT)/pyramid
DEV_TEST_DB_URL  ?= postgresql+psycopg://pyramid:$(DEV_DB_PASSWORD)@127.0.0.1:$(DEV_DB_PORT)/pyramid_test

help:  ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

dev: up  ## Start the development stack
	$(COMPOSE) logs -f backend

up:  ## Start containers
	$(COMPOSE) up -d

down:  ## Stop containers
	$(COMPOSE) down

logs:  ## Tail all logs
	$(COMPOSE) logs -f

test:  ## Run the whole backend test suite
	$(COMPOSE) exec backend pytest

test-unit:  ## Unit tests only
	$(COMPOSE) exec backend pytest tests/unit -q

test-integration:  ## Integration tests (need the database)
	$(COMPOSE) exec backend pytest tests/integration -q

lint:  ## Ruff + mypy
	$(COMPOSE) exec backend ruff check .
	$(COMPOSE) exec backend mypy app rule_engine ai_pipeline

format:  ## Ruff format
	$(COMPOSE) exec backend ruff format .

db-up:  ## Start the development PostgreSQL and Adminer (http://127.0.0.1:8081), both on 127.0.0.1, and wait until ready
	$(COMPOSE_DEV) up -d --wait db adminer

db-down:  ## Stop the development PostgreSQL (data kept in the named volume)
	$(COMPOSE_DEV) down

db-reset:  ## DEV ONLY: delete the development database volume, recreate it and migrate
	@if [ "$$ENVIRONMENT" = "production" ]; then echo "refusing: db-reset is for development only (ENVIRONMENT=production)"; exit 1; fi
	$(COMPOSE_DEV) down --volumes
	$(MAKE) db-up migrate

migrate:  ## Apply database migrations (alembic upgrade head) to DATABASE_URL, default: the development database
	cd backend && DATABASE_URL="$${DATABASE_URL:-$(DEV_DATABASE_URL)}" $(PY) -m alembic upgrade head

test-postgres:  ## Append-only trigger tests against the empty pyramid_test database of the dev container
	cd backend && PG_TEST_URL="$${PG_TEST_URL:-$(DEV_TEST_DB_URL)}" $(PY) -m pytest -q -m postgres tests

migration:  ## Create a migration: make migration m="add x"
	$(COMPOSE) exec backend alembic revision --autogenerate -m "$(m)"

food-tables:  ## Rebuild data/foods.csv etc. and the label map from data/raw/ (needs the downloads and openpyxl)
	$(PY) scripts/build_food_tables.py
	$(PY) scripts/build_olivegemma_label_map.py

seed:  ## Load the food tables (data/*.csv) into DATABASE_URL, default: the development database (idempotent)
	DATABASE_URL="$${DATABASE_URL:-$(DEV_DATABASE_URL)}" $(PY) scripts/seed_database.py

apply-withdrawals:  ## Re-delete the data of every withdrawn participant in DATABASE_URL (default: dev); RUN AFTER EVERY RESTORE
	DATABASE_URL="$${DATABASE_URL:-$(DEV_DATABASE_URL)}" $(PY) scripts/apply_withdrawals.py $(if $(IDS_FILE),--ids-file "$(IDS_FILE)")

# Κονσόλα: λογαριασμοί προσωπικού (docs/admin_console.md). Τα τρέχει άνθρωπος· τυπώνουν το κλειδί και το QR του TOTP
# ΜΙΑ φορά στο τερματικό. DATABASE_URL προεπιλογή: η βάση ανάπτυξης.
staff-create:  ## New console account: make staff-create LABEL=pi ROLE=pi|oncall (key + TOTP enrolment, once)
	DATABASE_URL="$${DATABASE_URL:-$(DEV_DATABASE_URL)}" $(PY) scripts/staff.py create --label "$(LABEL)" --role "$(ROLE)"

staff-reset-totp:  ## New TOTP secret for a console account (lost phone): make staff-reset-totp LABEL=...
	DATABASE_URL="$${DATABASE_URL:-$(DEV_DATABASE_URL)}" $(PY) scripts/staff.py reset-totp --label "$(LABEL)"

staff-disable:  ## Disable a console account: make staff-disable LABEL=...
	DATABASE_URL="$${DATABASE_URL:-$(DEV_DATABASE_URL)}" $(PY) scripts/staff.py disable --label "$(LABEL)"

staff-list:  ## Console accounts: label, role, active, locked (no secrets)
	DATABASE_URL="$${DATABASE_URL:-$(DEV_DATABASE_URL)}" $(PY) scripts/staff.py list

smoke:  ## End-to-end check in a temporary database (created, migrated, seeded, dropped); needs make db-up
	PY=$(PY) scripts/smoke_test.sh

models:  ## Download the public photo models into models/ at their pins; FOOD_GATE_FROM=<dir> copies the private food gate
	$(PY) scripts/download_models.py $(if $(FOOD_GATE_FROM),--food-gate-from "$(FOOD_GATE_FROM)")

krikri:  ## Krikri locally through Ollama (CPU is fine, slow): pulls the Q4_K_M (~5 GB), creates pyramid-krikri
	scripts/setup_krikri.sh

rag:  ## Build the ChromaDB store (backend/rag_db/) from the approved sources of data/rag_sources.csv; RAG_FLAGS=--allow-draft in development
	$(PY) scripts/ingest_rag_sources.py --build $(RAG_FLAGS)

frontend:  ## Run the Vite dev server
	cd frontend && npm run dev

build-frontend:  ## Production frontend build (copies and checks the browser models first: scripts/sync_models.sh)
	scripts/sync_models.sh
	cd frontend && npm ci && npm run build

check-ephemeral:  ## Verify no photo can survive on disk (Rule 7)
	./scripts/check_ephemeral.sh

deploy:  ## Build and start the production stack
	$(MAKE) build-frontend
	$(COMPOSE_PROD) build
	$(COMPOSE_PROD) up -d
	$(COMPOSE_PROD) exec backend alembic upgrade head
	$(MAKE) check-ephemeral

clean:  ## Remove caches and build artefacts
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf frontend/dist .pytest_cache .ruff_cache .mypy_cache
