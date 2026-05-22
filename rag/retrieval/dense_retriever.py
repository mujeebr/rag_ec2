"""Semantic retrieval via Chroma and OpenAI embeddings.

Embeds the user query and returns nearest neighbor chunks by cosine distance.
"""

from typing import Any

from chromadb import Collection
from langchain_openai import OpenAIEmbeddings
from loguru import logger

from rag.domain.query_models import RetrievedChunk
from rag.retrieval.protocols import IRetriever


class DenseRetriever(IRetriever):
    """Semantic search over Chroma using query embeddings."""

    def __init__(
        self,
        collection: Collection,
        embedder: OpenAIEmbeddings,
    ) -> None:
        """Bind a Chroma collection and an OpenAI embedding client."""
        self._collection = collection
        self._embedder = embedder

    def retrieve(self, query: str, top_k: int) -> list[RetrievedChunk]:
        """Return the ``top_k`` chunks most similar to ``query`` by embedding distance."""
        if self._collection.count() == 0:
            logger.warning("Chroma collection is empty — run ingestion first")
            return []

        vector = self._embedder.embed_query(query)
        result = self._collection.query(
            query_embeddings=[vector],
            n_results=min(top_k, self._collection.count()),
            include=["documents", "metadatas", "distances"],
        )

        return self._to_chunks(result, score_from_distance=True)

    @staticmethod
    def _to_chunks(
        result: dict[str, Any],
        *,
        score_from_distance: bool,
    ) -> list[RetrievedChunk]:
        """Map a Chroma query result dict into ``RetrievedChunk`` instances."""
        ids = (result.get("ids") or [[]])[0]
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]

        chunks: list[RetrievedChunk] = []
        for idx, chunk_id in enumerate(ids):
            meta = metadatas[idx] if idx < len(metadatas) else {}
            if score_from_distance and idx < len(distances):
                # Cosine distance: lower is better → invert for ranking score
                score = 1.0 - float(distances[idx])
            else:
                score = 0.0

            chunks.append(
                RetrievedChunk(
                    chunk_id=chunk_id,
                    doc_id=str(meta.get("doc_id", "")),
                    text=documents[idx] if idx < len(documents) else "",
                    score=score,
                    metadata=dict(meta or {}),
                )
            )
        return chunks
