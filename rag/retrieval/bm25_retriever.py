"""Lexical retrieval with BM25 over the Chroma corpus.

Builds an in-memory BM25 index from all stored chunk texts for keyword-style search.
"""

from typing import Any

from chromadb import Collection
from loguru import logger
from rank_bm25 import BM25Okapi

from rag.domain.query_models import RetrievedChunk
from rag.retrieval.protocols import IRetriever


class BM25Retriever(IRetriever):
    """Keyword search over all chunk texts loaded from Chroma."""

    def __init__(self, collection: Collection) -> None:
        """Load corpus from Chroma and build an in-memory BM25 index."""
        self._collection = collection
        self._ids: list[str] = []
        self._documents: list[str] = []
        self._metadatas: list[dict[str, Any]] = []
        self._bm25: BM25Okapi | None = None
        self._refresh_index()

    def _refresh_index(self) -> None:
        """Rebuild the BM25 index from the current Chroma collection contents."""
        data = self._collection.get(include=["documents", "metadatas"])
        self._ids = data.get("ids") or []
        self._documents = data.get("documents") or []
        self._metadatas = data.get("metadatas") or []

        if not self._documents:
            self._bm25 = None
            return

        tokenized = [doc.lower().split() for doc in self._documents]
        self._bm25 = BM25Okapi(tokenized)
        logger.debug("BM25 index built over {} documents", len(self._documents))

    def retrieve(self, query: str, top_k: int) -> list[RetrievedChunk]:
        """Return the ``top_k`` chunks with highest BM25 scores for ``query``."""
        if not self._bm25 or not self._documents:
            return []

        scores = self._bm25.get_scores(query.lower().split())
        ranked_indices = sorted(
            range(len(scores)),
            key=lambda i: scores[i],
            reverse=True,
        )[:top_k]

        chunks: list[RetrievedChunk] = []
        for index in ranked_indices:
            chunks.append(
                RetrievedChunk(
                    chunk_id=self._ids[index],
                    doc_id=str(self._metadatas[index].get("doc_id", "")),
                    text=self._documents[index],
                    score=float(scores[index]),
                    metadata=dict(self._metadatas[index] or {}),
                )
            )
        return chunks
