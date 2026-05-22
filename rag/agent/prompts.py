"""Prompt templates and formatting helpers for the RAG agent.

Builds system/answer prompts from retrieved chunks and Redis chat history.
"""

from rag.domain.query_models import ChatMessage, RetrievedChunk

SYSTEM_PROMPT = """You are a helpful assistant that answers questions using only the provided context.
If the context does not contain enough information, say you don't know based on the available documents.
Cite relevant details from the context. Be concise and accurate."""

ANSWER_PROMPT = """Context:
{context}

Conversation history:
{history}

User question: {question}

Answer:"""


def format_context(chunks: list[RetrievedChunk]) -> str:
    """Render retrieved chunks as numbered context blocks for the LLM."""
    if not chunks:
        return "(No relevant documents found.)"
    parts = []
    for index, chunk in enumerate(chunks, start=1):
        title = chunk.metadata.get("title", chunk.doc_id)
        parts.append(f"[{index}] ({title})\n{chunk.text}")
    return "\n\n---\n\n".join(parts)


def format_history(messages: list[ChatMessage]) -> str:
    """Render prior user/assistant turns as plain text for the LLM."""
    if not messages:
        return "(No prior messages.)"
    lines = [f"{m.role.capitalize()}: {m.content}" for m in messages]
    return "\n".join(lines)
