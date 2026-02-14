# Implementation Tasks

## Phase 1: Platform Bootstrap
- [x] Add `docker-compose.yml` with Postgres + Superset
- [x] Add `.env.example` with Postgres/Superset settings
- [x] Add `.gitignore`, `Makefile`, and Python dependencies

## Phase 2: Local Ingestion Pipeline
- [x] Implement synthetic JSONL partition generator (`runner/generate_synth.py`)
- [x] Implement pluggable source contract (`runner/source_base.py`)
- [x] Implement local filesystem source (`runner/source_local.py`)
- [x] Add Azure Blob source stub (`runner/source_azure_blob.py`)
- [x] Implement idempotent bronze ingestion (`runner/ingest_bronze.py`)

## Phase 3: Warehouse Modeling (dbt)
- [x] Create dbt project + local profile
- [x] Define bronze source metadata
- [x] Build typed silver request model
- [x] Build 3 gold metric models
- [x] Add basic dbt schema tests

## Phase 4: Dashboard Enablement
- [x] Add Superset config and init script
- [x] Document manual datasource + dashboard flow

## Phase 5: Validation
- [ ] Bring up docker stack and run full demo locally
- [ ] Verify Superset dashboard renders all 3 metrics
