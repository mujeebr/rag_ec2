"""Semantic retrieval via Chroma + OpenAI embeddings."""

from chromadb import Collection
from langchain_openai import OpenAIEmbeddings
from loguru import logger

from rag.domain.query_models import RetrievedChunk
from rag.retrieval.protocols import IRetriever


class DenseRetriever(IRetriever):
    def __init__(
        self,
        collection: Collection,
        embedder: OpenAIEmbeddings,
    ) -> None:
        self._collection = collection
        self._embedder = embedder

    def retrieve(self, query: str, top_k: int) -> list[RetrievedChunk]:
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
    def _to_chunks(result: dict, *, score_from_distance: bool) -> list[RetrievedChunk]:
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
