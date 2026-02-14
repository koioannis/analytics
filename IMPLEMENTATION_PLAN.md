Below is a concrete implementation plan a coding agent can follow to ship a **fast POC**:

* **Input:** Hive-partitioned **JSONL** request logs (local first, later Azure Blob)
* **Storage:** PostgreSQL with a **bronze** raw table (`JSONB payload`)
* **Transform:** dbt builds **silver** + **gold** in Postgres
* **Dashboard:** Apache Superset reads `gold.*`
* **Metrics workflow:** add a SQL model → manually rerun dbt (no CI in v1)
* **Local dev:** docker-compose starts Postgres+Superset; synthetic JSONL generator creates partitions

---

## 0) Deliverables and acceptance criteria

### Deliverables

1. `docker-compose.yml` that runs Postgres + Superset locally
2. `runner/` pipeline that:

   * reads local Hive partitions of JSONL
   * ingests into `bronze.request_events` (idempotent)
3. `dbt/` project with:

   * `silver.requests` model (typed columns)
   * a few sample `gold.metric_*` models
4. Superset:

   * connected to Postgres
   * at least 1 dashboard showing 2–3 metrics

### Acceptance criteria

* Running **one command sequence** from a clean checkout yields a working dashboard.
* Adding a new metric SQL file + rerunning `dbt run` makes it appear in Superset.
* Source adapter design makes it easy to switch from local filesystem → Azure Blob.

---

## 1) Repo structure (create exactly this)

```
poc-analytics/
  docker-compose.yml
  .env.example

  data/                     # local synthetic hive partitions (gitignored)
    requests/
      year=2026/month=02/day=14/hour=10/part-0001.jsonl

  runner/
    __init__.py
    config.py
    generate_synth.py
    source_base.py
    source_local.py
    source_azure_blob.py     # stub in v1, implemented later
    ingest_bronze.py
    README.md

  dbt/
    dbt_project.yml
    profiles.yml             # local profiles (use DBT_PROFILES_DIR=./dbt)
    models/
      bronze/
        sources.yml
      silver/
        requests.sql
        schema.yml
      gold/
        metric_requests_per_minute.sql
        metric_error_rate_by_route.sql
        metric_p95_latency_by_route.sql
        schema.yml

  superset/
    superset_config.py
    init_superset.sh

  Makefile                   # convenience commands
  requirements.txt           # runner deps (python)
```

Add `data/` to `.gitignore`.

---

## 2) Synthetic data contract (schema + partitions)

### JSONL line (synthetic “request event”)

Each line is one JSON object, e.g.:

```json
{
  "request_id": "req_01HZYK...",
  "ts": "2026-02-14T10:03:21.123Z",
  "tenant_id": "t_001",
  "user_id": "u_123",
  "route": "/v1/chat/completions",
  "method": "POST",
  "status": 200,
  "latency_ms": 187.3,
  "request_bytes": 1421,
  "response_bytes": 9820,
  "app": "gateway",
  "env": "prod"
}
```

### Hive partition path (local)

Write files into:

`data/requests/year=YYYY/month=MM/day=DD/hour=HH/part-XXXX.jsonl`

This lets you test partition discovery + incremental ingestion without Azure.

---

## 3) Postgres “bronze” schema (create via runner)

Create a schema layout:

* `bronze` = raw append-only, minimal typing
* `silver` = typed view/table from JSONB
* `gold` = metric tables/views

### Bronze table (idempotent ingestion)

```sql
CREATE SCHEMA IF NOT EXISTS bronze;

CREATE TABLE IF NOT EXISTS bronze.request_events (
  source_file      TEXT NOT NULL,
  line_no          INTEGER NOT NULL,
  partition_year   INTEGER NOT NULL,
  partition_month  INTEGER NOT NULL,
  partition_day    INTEGER NOT NULL,
  partition_hour   INTEGER NOT NULL,
  ingested_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  payload          JSONB NOT NULL,

  PRIMARY KEY (source_file, line_no)
);

CREATE INDEX IF NOT EXISTS idx_request_events_ts
  ON bronze.request_events ((payload->>'ts'));

CREATE INDEX IF NOT EXISTS idx_request_events_route
  ON bronze.request_events ((payload->>'route'));
```

Notes:

* `PRIMARY KEY (source_file, line_no)` makes ingestion **repeatable** (safe to rerun).
* Partition columns let you prune / reason about ingestion.

---

## 4) Runner design (local first, Azure later)

### 4.1 Source interface (pluggable)

Create `runner/source_base.py`:

* `list_objects(since_watermark) -> iterable[ObjectRef]`
* `open_object(obj) -> file-like (text) or bytes`
* `parse_partitions(obj.path) -> year, month, day, hour`
* watermark is “last processed object path” or timestamp

`ObjectRef` fields:

* `path: str` (e.g., `year=2026/month=02/.../part-0001.jsonl`)
* `etag/hash: str | None` (optional, later)
* `last_modified: datetime | None` (optional, later)

### 4.2 Local source (implement now)

`runner/source_local.py`:

* root dir: `data/requests/`
* glob `year=*/month=*/day=*/hour=*/*.jsonl`
* watermark file: `state/watermark.json` storing last processed `path` (or last modified time)

### 4.3 Azure Blob source (stub now, implement later)

`runner/source_azure_blob.py` (v1 stub):

* define config keys and method signatures
* later implement with Azure SDK

**Planned Azure config keys**:

* `AZURE_STORAGE_ACCOUNT`
* `AZURE_CONTAINER`
* auth: either

  * `AZURE_STORAGE_CONNECTION_STRING`, or
  * managed identity (later), or
  * SAS URL/prefix

Implementation approach (later):

* list blobs by prefix (optionally by date partitions)
* download blob to a temp file (simplest + robust)
* reuse the same ingestion logic as local

---

## 5) Ingestion logic (DuckDB optional, simplest first)

For a fast POC, don’t overengineer: read JSONL line-by-line and insert.

### 5.1 Ingest script contract

`runner/ingest_bronze.py` should support:

* `--source local|azure`
* `--root data/requests` (local)
* `--since-watermark state/watermark.json` (default)
* `--limit-files N` (debug)
* `--dry-run` (debug)

Algorithm:

1. Load watermark (if missing, treat as empty).
2. `source.list_objects()` sorted by path.
3. For each file:

   * parse partitions from path
   * stream lines with line numbers
   * batch insert into Postgres using `execute_values` (fast)
   * ignore conflicts on PK (idempotent)
4. Update watermark after each file successfully ingested.

Insert SQL (Python uses `ON CONFLICT DO NOTHING`):

```sql
INSERT INTO bronze.request_events
(source_file, line_no, partition_year, partition_month, partition_day, partition_hour, payload)
VALUES %s
ON CONFLICT (source_file, line_no) DO NOTHING;
```

### 5.2 Python dependencies (runner)

`requirements.txt`:

* `psycopg2-binary`
* `python-dotenv`
* `pydantic` (optional)
* `tqdm` (optional)
* (later) `azure-storage-blob`

---

## 6) dbt project (silver + gold)

### 6.1 dbt profiles (local)

Put `dbt/profiles.yml` in-repo and run with:
`DBT_PROFILES_DIR=./dbt`

Example `profiles.yml`:

```yaml
poc_analytics:
  target: dev
  outputs:
    dev:
      type: postgres
      host: localhost
      user: postgres
      password: postgres
      port: 5432
      dbname: analytics
      schema: public
```

### 6.2 Bronze source definition

`dbt/models/bronze/sources.yml`:

```yaml
version: 2
sources:
  - name: bronze
    schema: bronze
    tables:
      - name: request_events
```

### 6.3 Silver model (typed view)

`dbt/models/silver/requests.sql` (materialized as view):

```sql
{{ config(materialized='view', schema='silver') }}

select
  (payload->>'request_id')                    as request_id,
  (payload->>'tenant_id')                     as tenant_id,
  (payload->>'user_id')                       as user_id,
  (payload->>'route')                         as route,
  (payload->>'method')                        as method,
  nullif(payload->>'status','')::int          as status,
  nullif(payload->>'latency_ms','')::float    as latency_ms,
  nullif(payload->>'request_bytes','')::int   as request_bytes,
  nullif(payload->>'response_bytes','')::int  as response_bytes,
  (payload->>'app')                           as app,
  (payload->>'env')                           as env,
  (payload->>'ts')::timestamptz               as ts,

  partition_year, partition_month, partition_day, partition_hour,
  source_file, line_no
from {{ source('bronze','request_events') }}
where payload ? 'ts';
```

Add `dbt/models/silver/schema.yml` with basic tests:

* not null: `request_id`, `ts`, `route`
* accepted values: `method` in GET/POST/etc. (optional)

### 6.4 Gold metric models (start with 3)

**Requests per minute**
`dbt/models/gold/metric_requests_per_minute.sql`:

```sql
{{ config(materialized='view', schema='gold') }}

select
  date_trunc('minute', ts) as minute_ts,
  count(*) as request_count
from {{ ref('requests') }}
group by 1;
```

**Error rate by route**

```sql
{{ config(materialized='view', schema='gold') }}

select
  date_trunc('hour', ts) as hour_ts,
  route,
  count(*) filter (where status >= 500) as errors_5xx,
  count(*) as total,
  (count(*) filter (where status >= 500))::float / nullif(count(*),0) as error_rate_5xx
from {{ ref('requests') }}
group by 1,2;
```

**p95 latency by route**

```sql
{{ config(materialized='view', schema='gold') }}

select
  date_trunc('hour', ts) as hour_ts,
  route,
  percentile_cont(0.95) within group (order by latency_ms) as p95_latency_ms
from {{ ref('requests') }}
where latency_ms is not null
group by 1,2;
```

### 6.5 “Add a new metric” workflow (manual)

* Add `dbt/models/gold/metric_<name>.sql`
* Run:

  * `dbt run --select gold.metric_<name>` (or just `dbt run`)

Superset will see a new view under schema `gold`.

---

## 7) Superset + Postgres local setup (docker-compose)

### 7.1 Postgres container

* DB name: `analytics`
* user/pass: `postgres/postgres`
* port: 5432

### 7.2 Superset container

Use Superset image; mount:

* `superset/superset_config.py`
* optional init script

`superset_config.py` should set:

* `SECRET_KEY`
* metadata DB URI (use same Postgres but different database, e.g. `superset`), or SQLite for quickest POC

**Fastest POC:** use SQLite metadata (default) and just connect Superset to `analytics` as a datasource.

### 7.3 Init script

`superset/init_superset.sh`:

* `superset db upgrade`
* `superset fab create-admin` (use env vars)
* `superset init`

Also optionally auto-add the Postgres datasource later (can be manual in UI for POC).

---

## 8) Makefile (one-liners for the agent)

Example targets:

* `make up` → start docker compose
* `make gen` → generate synthetic partitions
* `make ingest` → ingest bronze
* `make dbt` → run dbt models
* `make superset-init` → init admin user
* `make demo` → gen + ingest + dbt

Pseudo Makefile:

```make
up:
	docker compose up -d

gen:
	python -m runner.generate_synth --out data/requests --hours 6 --events-per-hour 2000

ingest:
	python -m runner.ingest_bronze --source local --root data/requests

dbt:
	cd dbt && DBT_PROFILES_DIR=. dbt run

demo: gen ingest dbt
	@echo "Open Superset at http://localhost:8088"
```

---

## 9) Local testing procedure (what the agent should run)

1. Copy `.env.example` → `.env` (fill Postgres/Superset env vars)
2. `make up`
3. `make superset-init`
4. `make demo`
5. Open Superset:

   * Add database connection to Postgres `analytics`
   * Explore schema `gold`
   * Build charts from `gold.metric_*`
   * Create a dashboard

---

## 10) Later: plugging into Azure Blob Storage

### Keep the ingestion code identical

Only swap `LocalSource` → `AzureBlobSource`.

**AzureBlobSource implementation plan (later):**

* Use `azure-storage-blob`
* `list_blobs(name_starts_with="requests/year=")` and filter by watermark/path
* For each blob:

  * download to temp file OR stream lines
  * call the same `ingest_file_lines(...)`

**Watermark strategy**

* v1: store last processed blob `name` in `state/watermark.json`
* later: store in Postgres table `pipeline_state` (so it’s shared across runs)

---

## 11) Synthetic data generator details (so metrics look realistic)

`runner/generate_synth.py` should:

* generate `N` hours of partitions
* routes distribution (e.g. 70% `/v1/chat/completions`, 20% `/v1/embeddings`, 10% `/health`)
* status distribution with occasional 500/429 spikes
* latency with route-specific distributions (e.g. lognormal)
* tenant_id/user_id cardinality

This ensures dashboards show something meaningful.

---

## What the coding agent should do first (ordered checklist)

1. **docker-compose**: Postgres + Superset running
2. **synthetic generator**: produces local hive partitions
3. **bronze DDL + ingestion**: idempotent inserts from local source
4. **dbt models**: silver + 3 gold metrics
5. **manual Superset setup doc**: how to add datasource + create dashboard
6. **Azure stub**: config + placeholder class + TODOs

---

If you want, I can also include a “minimal default Superset dashboard” bootstrap (via Superset CLI/import), but for the fastest POC it’s usually quicker to build 2–3 charts manually once the `gold` views exist.
