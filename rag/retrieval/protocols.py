"""Retrieval abstractions (`IRetriever`, `IReranker`).

Used by the LangGraph agent to fetch and trim context chunks before GPT-4o generation.
"""

from abc import ABC, abstractmethod

from rag.domain.query_models import RetrievedChunk


class IRetriever(ABC):
    """Return ranked text chunks for a natural-language query."""

    @abstractmethod
    def retrieve(self, query: str, top_k: int) -> list[RetrievedChunk]:
        """Return ranked chunks for a query."""


class IReranker(ABC):
    """Re-order retrieved chunks before they are passed to the LLM."""

    @abstractmethod
    def rerank(
        self, query: str, chunks: list[RetrievedChunk], top_k: int
    ) -> list[RetrievedChunk]:
        """Re-order and trim chunks for generation."""
