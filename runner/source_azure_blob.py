from __future__ import annotations

from typing import Iterable, TextIO

from runner.source_base import ObjectRef, SourceBase


class AzureBlobSource(SourceBase):
    """v1 stub.

    Planned config keys:
      - AZURE_STORAGE_ACCOUNT
      - AZURE_CONTAINER
      - AZURE_STORAGE_CONNECTION_STRING (or managed identity/SAS later)
    """

    def __init__(self, container: str | None = None, prefix: str = "requests/") -> None:
        self.container = container
        self.prefix = prefix

    def list_objects(self, since_watermark: str | None = None) -> Iterable[ObjectRef]:
        raise NotImplementedError(
            "AzureBlobSource is not implemented in v1. Use --source local for now."
        )

    def open_object(self, obj: ObjectRef) -> TextIO:
        raise NotImplementedError(
            "AzureBlobSource is not implemented in v1. Use --source local for now."
        )

    def parse_partitions(self, obj_path: str) -> tuple[int, int, int, int]:
        raise NotImplementedError(
            "AzureBlobSource is not implemented in v1. Use --source local for now."
        )
