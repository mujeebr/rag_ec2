"""Retrieval-layer protocols."""

from abc import ABC, abstractmethod

from rag.domain.query_models import RetrievedChunk


class IRetriever(ABC):
    @abstractmethod
    def retrieve(self, query: str, top_k: int) -> list[RetrievedChunk]:
        """Return ranked chunks for a query."""


class IReranker(ABC):
    @abstractmethod
    def rerank(
        self, query: str, chunks: list[RetrievedChunk], top_k: int
    ) -> list[RetrievedChunk]:
        """Re-order and trim chunks for generation."""
