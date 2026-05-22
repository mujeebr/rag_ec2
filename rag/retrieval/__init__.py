"""Retrieval package public exports.

Primary entry: `HybridRetriever` (dense Chroma + BM25 fused with RRF).
"""

from rag.retrieval.hybrid_retriever import HybridRetriever

__all__ = ["HybridRetriever"]
