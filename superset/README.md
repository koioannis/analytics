# Superset Setup (POC)

1. Start stack:

```bash
make up
```

2. Ensure Superset metadata/admin are initialized:

```bash
make superset-init
```

3. Run the full pipeline and Superset asset sync:

```bash
make demo
```

4. Open Superset at [http://localhost:8088](http://localhost:8088) and login with your `SUPERSET_ADMIN_*` credentials.

## What is auto-provisioned

- Database connection: `analytics`
- Datasets in schema `gold`:
  - `metric_requests_per_minute`
  - `metric_error_rate_by_route`
  - `metric_p95_latency_by_route`

If datasets are missing (for example before dbt has created `gold` views), rerun:

```bash
make superset-sync
```

## Build dashboard from `gold` views

1. Charts -> + Chart.
2. Pick one of the pre-provisioned datasets above.
3. Create 2-3 charts and save them.
4. Dashboards -> + Dashboard and add the charts.
