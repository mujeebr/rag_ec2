"""JSON-file implementation of `IMetadataStore`.

Single `metadata.json` file under `data/` for local ingest and tests.
"""

import json
from pathlib import Path

from loguru import logger

from rag.domain.models import DocumentMetadata
from rag.storage.protocols import IMetadataStore


class LocalMetadataStore(IMetadataStore):
    """Persist document metadata in a single JSON file on disk."""

    def __init__(self, path: Path) -> None:
        """Open or create the JSON file at ``path``."""
        self._path = path
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if not self._path.exists():
            self._path.write_text("{}", encoding="utf-8")

    def _read_all(self) -> dict[str, dict[str, object]]:
        """Load the full metadata map from disk."""
        return json.loads(self._path.read_text(encoding="utf-8"))

    def _write_all(self, data: dict[str, dict[str, object]]) -> None:
        """Persist the full metadata map to disk."""
        self._path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def get(self, doc_id: str) -> DocumentMetadata | None:
        """Fetch metadata for ``doc_id``, or ``None`` if not ingested."""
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
        """Insert or replace metadata for a document in the JSON file."""
        data = self._read_all()
        data[metadata.doc_id] = metadata.to_dict()
        self._write_all(data)
        logger.info("Saved local metadata for doc_id={}", metadata.doc_id)

    def get_content_hash(self, doc_id: str) -> str | None:
        """Return the stored content hash for change detection, if any."""
        meta = self.get(doc_id)
        return meta.content_hash if meta else None
