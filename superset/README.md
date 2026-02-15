# Superset Setup (POC)

1. Start stack:

```bash
make up
```

`make up` builds the custom Superset image (`superset/Dockerfile`) that includes the Postgres driver.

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

If the Postgres connection is missing, rerun:

```bash
make superset-sync
```

## Build dashboard from `gold` views

1. Data -> Datasets -> + Dataset.
2. Choose connection `analytics`, schema `gold`, and the table/view you want.
3. Create 2-3 charts and save them.
4. Dashboards -> + Dashboard and add the charts.
