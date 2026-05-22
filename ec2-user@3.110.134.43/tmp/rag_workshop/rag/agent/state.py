"""LangGraph agent state."""

from typing import TypedDict

from rag.domain.query_models import ChatMessage, RetrievedChunk


class AgentState(TypedDict):
    session_id: str
    question: str
    history: list[ChatMessage]
    retrieved_chunks: list[RetrievedChunk]
    reranked_chunks: list[RetrievedChunk]
    answer: str
