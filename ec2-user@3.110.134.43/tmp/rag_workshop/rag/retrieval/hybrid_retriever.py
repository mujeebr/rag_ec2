"""Hybrid retriever: dense + BM25 fused with RRF."""

from rag.domain.query_models import RetrievedChunk
from rag.retrieval.protocols import IRetriever
from rag.retrieval.rrf import reciprocal_rank_fusion


class HybridRetriever(IRetriever):
    def __init__(
        self,
        dense: IRetriever,
        sparse: IRetriever,
    ) -> None:
        self._dense = dense
        self._sparse = sparse

    def retrieve(self, query: str, top_k: int) -> list[RetrievedChunk]:
        dense_hits = self._dense.retrieve(query, top_k)
        sparse_hits = self._sparse.retrieve(query, top_k)

        if not dense_hits and not sparse_hits:
            return []
        if not dense_hits:
            return sparse_hits[:top_k]
        if not sparse_hits:
            return dense_hits[:top_k]

        fused = reciprocal_rank_fusion([dense_hits, sparse_hits])
        return fused[:top_k]
