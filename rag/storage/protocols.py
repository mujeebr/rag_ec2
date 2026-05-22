"""Storage abstractions (object, metadata, vector).

Protocol classes let ingestion use S3 or local disk and DynamoDB or JSON without branching logic.
"""

from abc import ABC, abstractmethod
from collections.abc import Sequence

from rag.domain.models import ChunkRecord, DocumentMetadata


class IObjectStore(ABC):
    """Upload raw source files and cleaned Markdown (S3 or local)."""

    @abstractmethod
    def upload_raw(self, doc_id: str, source_path: str) -> str:
        """Upload original file; return storage key."""

    @abstractmethod
    def upload_markdown(self, doc_id: str, markdown: str) -> str:
        """Upload cleaned Markdown; return storage key."""


class IMetadataStore(ABC):
    """Read and write per-document ingestion metadata."""

    @abstractmethod
    def get(self, doc_id: str) -> DocumentMetadata | None:
        """Fetch metadata for a document, if present."""

    @abstractmethod
    def save(self, metadata: DocumentMetadata) -> None:
        """Persist document metadata."""

    @abstractmethod
    def get_content_hash(self, doc_id: str) -> str | None:
        """Return stored content hash for change detection."""


class IVectorStore(ABC):
    """Upsert embeddings and delete vectors by document id."""

    @abstractmethod
    def upsert(
        self,
        chunks: Sequence[ChunkRecord],
        embeddings: Sequence[list[float]],
    ) -> int:
        """Insert or update chunk vectors; return count written."""

    @abstractmethod
    def delete_by_doc_id(self, doc_id: str) -> None:
        """Remove all vectors for a document."""
