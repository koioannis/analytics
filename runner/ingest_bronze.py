from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from runner.config import PostgresConfig
from runner.source_azure_blob import AzureBlobSource
from runner.source_base import ObjectRef, SourceBase
from runner.source_local import LocalSource


BRONZE_DDL = """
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
"""

INSERT_SQL = """
INSERT INTO bronze.request_events
(source_file, line_no, partition_year, partition_month, partition_day, partition_hour, payload)
VALUES %s
ON CONFLICT (source_file, line_no) DO NOTHING;
"""


@dataclass
class IngestStats:
    files_seen: int = 0
    files_ingested: int = 0
    lines_read: int = 0
    rows_inserted: int = 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest partitioned JSONL files into bronze.request_events")
    parser.add_argument("--source", choices=["local", "azure"], default="local")
    parser.add_argument("--root", default="data/requests", help="Local root path (for --source local)")
    parser.add_argument(
        "--since-watermark",
        default="state/watermark.json",
        help="Path to watermark file storing last successful object path",
    )
    parser.add_argument("--limit-files", type=int, default=None, help="Process at most N files")
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument("--dry-run", action="store_true", help="Show files to ingest without writing")
    return parser.parse_args()


def load_source(source_name: str, root: str) -> SourceBase:
    if source_name == "local":
        return LocalSource(root=root)
    if source_name == "azure":
        return AzureBlobSource()
    raise ValueError(f"Unsupported source: {source_name}")


def load_watermark(path: Path) -> str | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("last_path")


def save_watermark(path: Path, last_path: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "last_path": last_path,
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def ensure_bronze_ddl(conn: Any) -> None:
    with conn.cursor() as cur:
        cur.execute(BRONZE_DDL)
    conn.commit()


def filtered_objects(
    source: SourceBase,
    since_watermark: str | None,
    limit_files: int | None,
) -> list[ObjectRef]:
    objects = list(source.list_objects(since_watermark=since_watermark))
    if limit_files is not None:
        return objects[:limit_files]
    return objects


def _file_rows(source: SourceBase, obj: ObjectRef) -> Iterable[tuple]:
    year, month, day, hour = source.parse_partitions(obj.path)

    with source.open_object(obj) as handle:
        for line_no, raw_line in enumerate(handle, start=1):
            line = raw_line.strip()
            if not line:
                continue

            try:
                payload = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON in {obj.path}:{line_no}") from exc

            yield (
                obj.path,
                line_no,
                year,
                month,
                day,
                hour,
                payload,
            )


def insert_batch(
    conn: Any,
    rows: list[tuple],
) -> int:
    if not rows:
        return 0

    from psycopg2.extras import Json, execute_values

    pg_rows = [
        (
            source_file,
            line_no,
            partition_year,
            partition_month,
            partition_day,
            partition_hour,
            Json(payload),
        )
        for (
            source_file,
            line_no,
            partition_year,
            partition_month,
            partition_day,
            partition_hour,
            payload,
        ) in rows
    ]

    with conn.cursor() as cur:
        execute_values(cur, INSERT_SQL, pg_rows, page_size=len(pg_rows))
        return max(cur.rowcount, 0)


def ingest_object(
    conn: Any,
    source: SourceBase,
    obj: ObjectRef,
    batch_size: int,
    stats: IngestStats,
) -> int:
    inserted_for_file = 0
    batch: list[tuple] = []

    for row in _file_rows(source, obj):
        stats.lines_read += 1
        batch.append(row)

        if len(batch) >= batch_size:
            inserted_for_file += insert_batch(conn, batch)
            batch.clear()

    if batch:
        inserted_for_file += insert_batch(conn, batch)

    return inserted_for_file


def _print_summary(stats: IngestStats, dry_run: bool) -> None:
    if dry_run:
        print(f"Dry run complete. Files matched: {stats.files_seen}")
        return

    print(
        "Ingestion complete: "
        f"files_seen={stats.files_seen}, "
        f"files_ingested={stats.files_ingested}, "
        f"lines_read={stats.lines_read}, "
        f"rows_inserted={stats.rows_inserted}"
    )


def main() -> None:
    args = parse_args()
    watermark_path = Path(args.since_watermark)
    since_watermark = load_watermark(watermark_path)
    source = load_source(args.source, args.root)

    objects = filtered_objects(
        source=source,
        since_watermark=since_watermark,
        limit_files=args.limit_files,
    )

    stats = IngestStats(files_seen=len(objects))

    if not objects:
        _print_summary(stats, dry_run=args.dry_run)
        return

    if args.dry_run:
        for obj in objects:
            print(obj.path)
        _print_summary(stats, dry_run=True)
        return

    db_cfg = PostgresConfig.from_env()
    dsn = db_cfg.to_dsn()

    try:
        import psycopg2
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "psycopg2 is required for ingestion. Install dependencies with: pip install -r requirements.txt"
        ) from exc

    # Keep connection lifecycle explicit so each file can commit independently
    # and safely advance the watermark after success.
    with psycopg2.connect(dsn) as conn:
        ensure_bronze_ddl(conn)

        for obj in objects:
            print(f"Ingesting {obj.path}")
            try:
                inserted = ingest_object(
                    conn=conn,
                    source=source,
                    obj=obj,
                    batch_size=args.batch_size,
                    stats=stats,
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise

            stats.files_ingested += 1
            stats.rows_inserted += inserted
            save_watermark(watermark_path, obj.path)

    _print_summary(stats, dry_run=False)


if __name__ == "__main__":
    main()
