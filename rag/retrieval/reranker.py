"""Rerank retrieved chunks before LLM context injection.

`TopKReranker` sorts by fused score; `LLMReranker` optionally scores passages with a small LLM.
"""

from langchain_openai import ChatOpenAI
from loguru import logger

from rag.domain.query_models import RetrievedChunk
from rag.retrieval.protocols import IReranker


class TopKReranker(IReranker):
    """Pass-through reranker: keep top-k by fused score."""

    def rerank(
        self, query: str, chunks: list[RetrievedChunk], top_k: int
    ) -> list[RetrievedChunk]:
        """Return the highest-scoring ``top_k`` chunks (query ignored)."""
        return sorted(chunks, key=lambda c: c.score, reverse=True)[:top_k]


class LLMReranker(IReranker):
    """Score each chunk with a lightweight LLM call (slower, higher quality)."""

    def __init__(self, llm: ChatOpenAI) -> None:
        """Store the chat model used to score passage relevance."""
        self._llm = llm

    def rerank(
        self, query: str, chunks: list[RetrievedChunk], top_k: int
    ) -> list[RetrievedChunk]:
        """Score each chunk with the LLM and return the top ``top_k`` by relevance."""
        if not chunks:
            return []

        scored: list[tuple[float, RetrievedChunk]] = []
        for chunk in chunks:
            prompt = (
                f"Query: {query}\n\n"
                f"Passage:\n{chunk.text[:1500]}\n\n"
                "Rate relevance from 0 to 10. Reply with only the number."
            )
            try:
                response = self._llm.invoke(prompt)
                score = float(str(response.content).strip().split()[0])
            except (ValueError, IndexError):
                score = chunk.score
                logger.warning("LLM rerank parse failed for {}", chunk.chunk_id)

            scored.append(
                (
                    score,
                    RetrievedChunk(
                        chunk_id=chunk.chunk_id,
                        doc_id=chunk.doc_id,
                        text=chunk.text,
                        score=score,
                        metadata=chunk.metadata,
                    ),
                )
            )

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [chunk for _, chunk in scored[:top_k]]
