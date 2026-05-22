"""Typed state for the LangGraph RAG workflow.

Keys passed between nodes: session, question, history, chunks, and final answer.
"""

from typing import TypedDict

from rag.domain.query_models import ChatMessage, RetrievedChunk


class AgentState(TypedDict):
    """State dictionary shared across LangGraph nodes during one chat turn."""

    session_id: str
    question: str
    history: list[ChatMessage]
    retrieved_chunks: list[RetrievedChunk]
    reranked_chunks: list[RetrievedChunk]
    answer: str
