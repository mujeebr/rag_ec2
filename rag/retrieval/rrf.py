"""Reciprocal Rank Fusion (RRF) for hybrid search.

Merges ranked lists from dense and sparse retrievers into a single relevance ordering.
"""

from collections import defaultdict

from rag.domain.query_models import RetrievedChunk


def reciprocal_rank_fusion(
    ranked_lists: list[list[RetrievedChunk]],
    *,
    k: int = 60,
) -> list[RetrievedChunk]:
    """Fuse multiple ranked lists; higher RRF score is better."""
    scores: dict[str, float] = defaultdict(float)
    by_id: dict[str, RetrievedChunk] = {}

    for ranked in ranked_lists:
        for rank, chunk in enumerate(ranked, start=1):
            scores[chunk.chunk_id] += 1.0 / (k + rank)
            by_id[chunk.chunk_id] = chunk

    fused = sorted(
        by_id.values(),
        key=lambda c: scores[c.chunk_id],
        reverse=True,
    )
    return [
        RetrievedChunk(
            chunk_id=c.chunk_id,
            doc_id=c.doc_id,
            text=c.text,
            score=scores[c.chunk_id],
            metadata=c.metadata,
        )
        for c in fused
    ]
