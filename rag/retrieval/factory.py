"""Build retriever and reranker from `Settings`.

Wires Chroma collection, OpenAI embeddings, hybrid retrieval, and optional LLM rerank.
"""

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from rag.config import Settings
from rag.retrieval.bm25_retriever import BM25Retriever
from rag.retrieval.dense_retriever import DenseRetriever
from rag.retrieval.hybrid_retriever import HybridRetriever
from rag.retrieval.protocols import IReranker, IRetriever
from rag.retrieval.reranker import LLMReranker, TopKReranker
from rag.storage.chroma_client import get_chroma_collection


def build_retriever(settings: Settings) -> IRetriever:
    """Build hybrid dense + BM25 retriever over the configured Chroma collection."""
    collection = get_chroma_collection(settings)
    embedder = OpenAIEmbeddings(
        api_key=settings.openai_api_key,
        model=settings.openai_embed_model,
    )
    dense = DenseRetriever(collection=collection, embedder=embedder)
    sparse = BM25Retriever(collection=collection)
    return HybridRetriever(dense=dense, sparse=sparse)


def build_reranker(settings: Settings) -> IReranker:
    """Build score-based or LLM-based reranker from settings."""
    if settings.use_llm_rerank:
        llm = ChatOpenAI(
            api_key=settings.openai_api_key,
            model="gpt-4o-mini",
            temperature=0,
        )
        return LLMReranker(llm=llm)
    return TopKReranker()
