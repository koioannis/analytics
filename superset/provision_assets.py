#!/usr/bin/env python3
from __future__ import annotations

import os
from typing import Iterable

from sqlalchemy import inspect
from superset import db
from superset.app import create_app
from superset.connectors.sqla.models import SqlaTable
from superset.models.core import Database


def _env(name: str, default: str) -> str:
    value = os.getenv(name, default).strip()
    return value or default


def _dataset_tables() -> list[str]:
    raw = _env(
        "SUPERSET_ANALYTICS_DATASETS",
        "metric_requests_per_minute,metric_error_rate_by_route,metric_p95_latency_by_route",
    )
    return [item.strip() for item in raw.split(",") if item.strip()]


def _ensure_database(db_name: str, db_uri: str) -> Database:
    database = db.session.query(Database).filter_by(database_name=db_name).one_or_none()
    if database is None:
        database = Database(database_name=db_name, expose_in_sqllab=True)
        print(f"Creating Superset database connection: {db_name}")
    else:
        print(f"Updating Superset database connection: {db_name}")

    database.set_sqlalchemy_uri(db_uri)
    database.expose_in_sqllab = True
    db.session.add(database)
    db.session.commit()
    return database


def _table_exists(database: Database, schema: str, table_name: str) -> bool:
    engine = database.get_sqla_engine()
    return inspect(engine).has_table(table_name, schema=schema)


def _ensure_dataset(database: Database, schema: str, table_name: str) -> None:
    if not _table_exists(database, schema, table_name):
        print(f"Skipping dataset {schema}.{table_name}: relation not found yet")
        return

    dataset = (
        db.session.query(SqlaTable)
        .filter_by(database_id=database.id, schema=schema, table_name=table_name)
        .one_or_none()
    )

    if dataset is None:
        dataset = SqlaTable(database_id=database.id, schema=schema, table_name=table_name)
        db.session.add(dataset)
        db.session.commit()
        print(f"Created dataset: {schema}.{table_name}")
    else:
        print(f"Dataset already exists: {schema}.{table_name}")

    dataset.fetch_metadata()
    db.session.add(dataset)
    db.session.commit()
    print(f"Metadata synced: {schema}.{table_name}")


def provision() -> None:
    db_name = _env("SUPERSET_ANALYTICS_DB_NAME", "analytics")
    db_uri = _env(
        "SUPERSET_ANALYTICS_DB_URI",
        "postgresql+psycopg2://postgres:postgres@postgres:5432/analytics",
    )
    schema = _env("SUPERSET_ANALYTICS_SCHEMA", "gold")
    tables = _dataset_tables()

    database = _ensure_database(db_name=db_name, db_uri=db_uri)
    for table_name in tables:
        _ensure_dataset(database=database, schema=schema, table_name=table_name)


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        provision()
