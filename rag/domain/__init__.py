"""Domain models for ingestion (documents, chunks, metadata).

Re-exports core dataclasses used across ingestion and storage layers.
"""

from rag.domain.models import (
    ChunkRecord,
    ConversionResult,
    DocumentMetadata,
    IngestionResult,
    SourceDocument,
)

__all__ = [
    "ChunkRecord",
    "ConversionResult",
    "DocumentMetadata",
    "IngestionResult",
    "SourceDocument",
]
