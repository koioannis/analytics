from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, TextIO

from runner.source_base import ObjectRef, SourceBase


_PARTITION_RE = re.compile(r"year=(\d{4})/month=(\d{2})/day=(\d{2})/hour=(\d{2})")


class LocalSource(SourceBase):
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def list_objects(self, since_watermark: str | None = None) -> Iterable[ObjectRef]:
        pattern = "year=*/month=*/day=*/hour=*/*.jsonl"
        all_files = sorted(self.root.glob(pattern))

        for file_path in all_files:
            rel_path = file_path.relative_to(self.root).as_posix()
            if since_watermark and rel_path <= since_watermark:
                continue
            stat = file_path.stat()
            yield ObjectRef(
                path=rel_path,
                last_modified=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
            )

    def open_object(self, obj: ObjectRef) -> TextIO:
        full_path = self.root / obj.path
        return full_path.open("r", encoding="utf-8")

    def parse_partitions(self, obj_path: str) -> tuple[int, int, int, int]:
        match = _PARTITION_RE.search(obj_path)
        if not match:
            raise ValueError(f"Object path does not contain hive partitions: {obj_path}")
        year, month, day, hour = map(int, match.groups())
        return year, month, day, hour
