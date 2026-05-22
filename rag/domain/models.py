"""Ingestion domain models.

Dataclasses representing source files, conversion output, text chunks, and
DynamoDB metadata written after a successful ingest run.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SourceDocument:
    """A file discovered for ingestion."""

    path: Path
    doc_id: str
    title: str
    source_format: str


@dataclass(frozen=True)
class ConversionResult:
    """Output of document conversion to Markdown."""

    doc_id: str
    markdown: str
    title: str
    source_path: Path


@dataclass(frozen=True)
class ChunkRecord:
    """A text chunk ready for embedding."""

    chunk_id: str
    doc_id: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class DocumentMetadata:
    """Metadata persisted after successful ingestion."""

    doc_id: str
    s3_key: str
    source: str
    title: str
    content_hash: str
    chunk_count: int
    ingested_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    def to_dict(self) -> dict[str, Any]:
        """Serialize metadata for DynamoDB or local JSON storage."""
        return {
            "doc_id": self.doc_id,
            "s3_key": self.s3_key,
            "source": self.source,
            "title": self.title,
            "hash": self.content_hash,
            "chunk_count": self.chunk_count,
            "ingested_at": self.ingested_at,
        }


@dataclass
class IngestionResult:
    """Summary of a single document ingestion run."""

    doc_id: str
    status: str  # "ingested" | "skipped" | "failed"
    chunk_count: int = 0
    message: str = ""
