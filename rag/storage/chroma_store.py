"""ChromaDB vector store implementation.

Upserts chunk embeddings and deletes vectors by `doc_id` during re-ingestion.
"""

from collections.abc import Sequence

from loguru import logger

from rag.config import Settings
from rag.domain.models import ChunkRecord
from rag.storage.chroma_client import get_chroma_collection
from rag.storage.protocols import IVectorStore


class ChromaVectorStore(IVectorStore):
    """Upsert and delete document chunk vectors in Chroma."""

    def __init__(self, settings: Settings) -> None:
        """Open the configured Chroma collection from application settings."""
        self._collection = get_chroma_collection(settings)
        logger.info("Chroma vector store ready: {}", settings.chroma_collection)

    def upsert(
        self,
        chunks: Sequence[ChunkRecord],
        embeddings: Sequence[list[float]],
    ) -> int:
        """Write chunk embeddings to Chroma; return the number of vectors stored."""
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings length mismatch")

        if not chunks:
            return 0

        ids = [c.chunk_id for c in chunks]
        documents = [c.text for c in chunks]
        metadatas = [
            {
                "doc_id": c.doc_id,
                **{k: str(v) for k, v in c.metadata.items()},
            }
            for c in chunks
        ]

        self._collection.upsert(
            ids=ids,
            embeddings=list(embeddings),
            documents=documents,
            metadatas=metadatas,
        )
        logger.info("Upserted {} chunks into Chroma", len(chunks))
        return len(chunks)

    def delete_by_doc_id(self, doc_id: str) -> None:
        """Remove all vectors belonging to ``doc_id`` before re-indexing."""
        existing = self._collection.get(where={"doc_id": doc_id})
        ids = existing.get("ids") or []
        if ids:
            self._collection.delete(ids=ids)
            logger.info("Deleted {} chunks for doc_id={}", len(ids), doc_id)
