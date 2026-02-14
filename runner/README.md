# Runner

Local-first ingestion pipeline for partitioned JSONL request logs.

## Commands

Generate synthetic data:

```bash
python -m runner.generate_synth --out data/requests --hours 6 --events-per-hour 2000
```

Ingest into Postgres bronze table:

```bash
python -m runner.ingest_bronze --source local --root data/requests --since-watermark state/watermark.json
```

Dry-run files that would be ingested:

```bash
python -m runner.ingest_bronze --source local --root data/requests --dry-run
```

## Design

- `SourceBase` defines a small pluggable source interface.
- `LocalSource` is fully implemented for hive-style paths.
- `AzureBlobSource` is a v1 stub with the same contract for future swap-in.
- Bronze ingestion is idempotent via `PRIMARY KEY (source_file, line_no)` and `ON CONFLICT DO NOTHING`.
