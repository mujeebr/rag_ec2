"""Prompt templates for the RAG agent."""

SYSTEM_PROMPT = """You are a helpful assistant that answers questions using only the provided context.
If the context does not contain enough information, say you don't know based on the available documents.
Cite relevant details from the context. Be concise and accurate."""

ANSWER_PROMPT = """Context:
{context}

Conversation history:
{history}

User question: {question}

Answer:"""


def format_context(chunks: list) -> str:
    if not chunks:
        return "(No relevant documents found.)"
    parts = []
    for index, chunk in enumerate(chunks, start=1):
        title = chunk.metadata.get("title", chunk.doc_id)
        parts.append(f"[{index}] ({title})\n{chunk.text}")
    return "\n\n---\n\n".join(parts)


def format_history(messages: list) -> str:
    if not messages:
        return "(No prior messages.)"
    lines = [f"{m.role.capitalize()}: {m.content}" for m in messages]
    return "\n".join(lines)
