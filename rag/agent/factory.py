"""Construct `RAGAgent` from application settings.

Wires retriever, reranker, chat store, and GPT-4o for the query pipeline.
"""

from langchain_openai import ChatOpenAI

from rag.agent.graph import RAGAgent
from rag.config import Settings
from rag.retrieval.factory import build_reranker, build_retriever
from rag.storage.factory import build_chat_history_store


def build_rag_agent(settings: Settings) -> RAGAgent:
    """Construct the LangGraph RAG agent used by the Streamlit UI."""
    llm = ChatOpenAI(
        api_key=settings.openai_api_key,
        model=settings.openai_chat_model,
        temperature=0.2,
        streaming=True,
    )
    return RAGAgent(
        retriever=build_retriever(settings),
        reranker=build_reranker(settings),
        chat_store=build_chat_history_store(settings),
        llm=llm,
        retriever_top_k=settings.retriever_top_k,
        rerank_top_k=settings.rerank_top_k,
        max_history_turns=settings.max_history_turns,
    )
