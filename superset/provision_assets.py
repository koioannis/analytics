#!/usr/bin/env python3
from __future__ import annotations

import os

from superset.app import create_app


def _env(name: str, default: str) -> str:
    value = os.getenv(name, default).strip()
    return value or default


def provision() -> None:
    # Import ORM objects only after Superset app has been initialized.
    from superset import db
    from superset.models.core import Database

    db_name = _env("SUPERSET_ANALYTICS_DB_NAME", "analytics")
    db_uri = _env(
        "SUPERSET_ANALYTICS_DB_URI",
        "postgresql+psycopg2://postgres:postgres@postgres:5432/analytics",
    )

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


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        provision()
