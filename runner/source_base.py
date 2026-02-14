from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, TextIO


@dataclass(frozen=True)
class ObjectRef:
    path: str
    etag: str | None = None
    last_modified: datetime | None = None


class SourceBase(ABC):
    @abstractmethod
    def list_objects(self, since_watermark: str | None = None) -> Iterable[ObjectRef]:
        """List objects in deterministic order, optionally after a watermark."""

    @abstractmethod
    def open_object(self, obj: ObjectRef) -> TextIO:
        """Open an object for text streaming."""

    @abstractmethod
    def parse_partitions(self, obj_path: str) -> tuple[int, int, int, int]:
        """Extract (year, month, day, hour) from a partitioned object path."""
