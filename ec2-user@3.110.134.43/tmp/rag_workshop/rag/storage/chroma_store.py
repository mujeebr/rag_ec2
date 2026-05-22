"""Chroma vector store implementation."""

from typing import Sequence

from loguru import logger

from rag.config import Settings
from rag.domain.models import ChunkRecord
from rag.storage.chroma_client import get_chroma_collection
from rag.storage.protocols import IVectorStore


class ChromaVectorStore(IVectorStore):
    def __init__(self, settings: Settings) -> None:
        self._collection = get_chroma_collection(settings)
        logger.info("Chroma vector store ready: {}", settings.chroma_collection)

    def upsert(
        self,
        chunks: Sequence[ChunkRecord],
        embeddings: Sequence[list[float]],
    ) -> int:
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
        existing = self._collection.get(where={"doc_id": doc_id})
        ids = existing.get("ids") or []
        if ids:
            self._collection.delete(ids=ids)
            logger.info("Deleted {} chunks for doc_id={}", len(ids), doc_id)
