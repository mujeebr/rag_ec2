"""Ingestion abstractions (converter, chunker, embedder, etc.).

Each step is a small interface so the pipeline stays testable and swappable (SOLID).
"""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from pathlib import Path

from rag.domain.models import (
    ChunkRecord,
    ConversionResult,
    SourceDocument,
)


class IDocumentConverter(ABC):
    """Convert a source file (PDF, DOCX, etc.) to Markdown."""

    @abstractmethod
    def convert(self, document: SourceDocument) -> ConversionResult:
        """Convert a source file to Markdown."""


class IMarkdownCleaner(ABC):
    """Normalize Markdown text after conversion."""

    @abstractmethod
    def clean(self, markdown: str) -> str:
        """Normalize and clean Markdown text."""


class IDocumentLoader(ABC):
    """Turn converted Markdown into chunk-ready records."""

    @abstractmethod
    def load(self, conversion: ConversionResult) -> list[ChunkRecord]:
        """Parse Markdown into chunk-ready records with metadata."""


class ITextChunker(ABC):
    """Split large texts into smaller overlapping chunks."""

    @abstractmethod
    def chunk(self, records: list[ChunkRecord]) -> list[ChunkRecord]:
        """Split text records into smaller chunks."""


class IEmbeddingService(ABC):
    """Produce embedding vectors for a batch of chunks."""

    @abstractmethod
    def embed(self, chunks: Sequence[ChunkRecord]) -> list[list[float]]:
        """Return embedding vectors aligned with input chunks."""


class IFileDiscovery(ABC):
    """List ingestible files under a path."""

    @abstractmethod
    def discover(self, path: Path) -> list[SourceDocument]:
        """Find ingestible files under a path."""
