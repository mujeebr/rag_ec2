"""Unit tests for hybrid retrieval and reranking.

Covers RRF fusion, hybrid retriever wiring, and top-k reranker trimming.
"""

from unittest.mock import MagicMock

from rag.domain.query_models import RetrievedChunk
from rag.retrieval.hybrid_retriever import HybridRetriever
from rag.retrieval.reranker import TopKReranker
from rag.retrieval.rrf import reciprocal_rank_fusion


def _chunk(chunk_id: str, score: float) -> RetrievedChunk:
    """Build a minimal RetrievedChunk for retrieval tests."""
    return RetrievedChunk(
        chunk_id=chunk_id,
        doc_id="doc",
        text=f"text {chunk_id}",
        score=score,
        metadata={},
    )


def test_rrf_promotes_chunks_in_both_lists() -> None:
    """Chunks appearing in both dense and sparse lists rank higher after RRF."""
    dense = [_chunk("a", 0.9), _chunk("b", 0.8)]
    sparse = [_chunk("b", 5.0), _chunk("c", 4.0)]
    fused = reciprocal_rank_fusion([dense, sparse])
    ids = [c.chunk_id for c in fused]
    assert "b" in ids[:2]


def test_hybrid_retriever_fuses() -> None:
    """Hybrid retriever returns chunks from both dense and sparse retrievers."""
    dense = MagicMock()
    dense.retrieve.return_value = [_chunk("a", 1.0)]
    sparse = MagicMock()
    sparse.retrieve.return_value = [_chunk("b", 2.0)]

    hybrid = HybridRetriever(dense=dense, sparse=sparse)
    results = hybrid.retrieve("query", top_k=2)
    assert len(results) == 2
    assert {c.chunk_id for c in results} == {"a", "b"}


def test_top_k_reranker_trims() -> None:
    """TopKReranker keeps only the highest-scoring k chunks."""
    reranker = TopKReranker()
    chunks = [_chunk("a", 1.0), _chunk("b", 0.5), _chunk("c", 0.1)]
    out = reranker.rerank("q", chunks, top_k=2)
    assert len(out) == 2
    assert out[0].chunk_id == "a"
