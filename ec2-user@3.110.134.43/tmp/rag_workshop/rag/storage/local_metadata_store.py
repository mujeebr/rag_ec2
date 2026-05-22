"""JSON-file metadata store for local development."""

import json
from pathlib import Path

from loguru import logger

from rag.domain.models import DocumentMetadata
from rag.storage.protocols import IMetadataStore


class LocalMetadataStore(IMetadataStore):
    def __init__(self, path: Path) -> None:
        self._path = path
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if not self._path.exists():
            self._path.write_text("{}", encoding="utf-8")

    def _read_all(self) -> dict[str, dict]:
        return json.loads(self._path.read_text(encoding="utf-8"))

    def _write_all(self, data: dict[str, dict]) -> None:
        self._path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def get(self, doc_id: str) -> DocumentMetadata | None:
        data = self._read_all()
        item = data.get(doc_id)
        if not item:
            return None
        return DocumentMetadata(
            doc_id=item["doc_id"],
            s3_key=item.get("s3_key", ""),
            source=item.get("source", ""),
            title=item.get("title", ""),
            content_hash=item.get("hash", ""),
            chunk_count=int(item.get("chunk_count", 0)),
            ingested_at=item.get("ingested_at", ""),
        )

    def save(self, metadata: DocumentMetadata) -> None:
        data = self._read_all()
        data[metadata.doc_id] = metadata.to_dict()
        self._write_all(data)
        logger.info("Saved local metadata for doc_id={}", metadata.doc_id)

    def get_content_hash(self, doc_id: str) -> str | None:
        meta = self.get(doc_id)
        return meta.content_hash if meta else None
