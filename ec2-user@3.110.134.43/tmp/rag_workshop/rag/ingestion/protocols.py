"""Ingestion-layer protocols (interface segregation)."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Sequence

from rag.domain.models import ChunkRecord, ConversionResult, DocumentMetadata, SourceDocument


class IDocumentConverter(ABC):
    @abstractmethod
    def convert(self, document: SourceDocument) -> ConversionResult:
        """Convert a source file to Markdown."""


class IMarkdownCleaner(ABC):
    @abstractmethod
    def clean(self, markdown: str) -> str:
        """Normalize and clean Markdown text."""


class IDocumentLoader(ABC):
    @abstractmethod
    def load(self, conversion: ConversionResult) -> list[ChunkRecord]:
        """Parse Markdown into chunk-ready records with metadata."""


class ITextChunker(ABC):
    @abstractmethod
    def chunk(self, records: list[ChunkRecord]) -> list[ChunkRecord]:
        """Split text records into smaller chunks."""


class IEmbeddingService(ABC):
    @abstractmethod
    def embed(self, chunks: Sequence[ChunkRecord]) -> list[list[float]]:
        """Return embedding vectors aligned with input chunks."""


class IFileDiscovery(ABC):
    @abstractmethod
    def discover(self, path: Path) -> list[SourceDocument]:
        """Find ingestible files under a path."""
