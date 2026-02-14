Semi-vibecoded simple analytics pipeline w/ superset.
Made with OpenAI GPT-5.3-Codex on Extra High (Thinking not the other one)


# POC Analytics Pipeline

Fast local POC for request-log analytics:

- Input: hive-partitioned JSONL logs (`data/requests/...`)
- Storage: Postgres `bronze.request_events` with raw `JSONB payload`
- Transform: dbt `silver` and `gold` models
- Dashboard: Superset on top of `gold.metric_*`

## Quick start

1. Install Python dependencies:

```bash
pip install -r requirements.txt
```

2. Copy env file:

```bash
cp .env.example .env
```

If `5432` is already in use locally, change `POSTGRES_PORT` in `.env` (for example `5433`).

3. Start services:

```bash
make up
```

4. Generate + ingest + model + Superset dataset sync:

```bash
make demo
```

5. Open Superset:

- URL: `http://localhost:8088`
- Setup guide: `superset/README.md`

## Add a new metric

1. Add `dbt/models/gold/metric_<name>.sql`
2. Run:

```bash
DBT_PROFILES_DIR=./dbt dbt run --project-dir dbt --select gold.metric_<name>
```

3. Refresh datasets in Superset under schema `gold`

If the dataset list is stale, run:

```bash
make superset-sync
```
