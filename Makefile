PYTHON ?= python3
DBT_PROFILES_DIR ?= ./dbt

ifneq (,$(wildcard .env))
include .env
export
endif

.PHONY: up down logs superset-init superset-sync gen ingest dbt demo

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f --tail=200

superset-init:
	docker compose exec superset /app/pythonpath/init_superset.sh

superset-sync:
	docker compose exec superset python /app/pythonpath/provision_assets.py

gen:
	$(PYTHON) -m runner.generate_synth --out data/requests --hours 6 --events-per-hour 2000

ingest:
	$(PYTHON) -m runner.ingest_bronze --source local --root data/requests --since-watermark state/watermark.json

dbt:
	DBT_PROFILES_DIR=$(DBT_PROFILES_DIR) dbt run --project-dir dbt

demo: gen ingest dbt superset-sync
	@echo "Open Superset at http://localhost:8088"
