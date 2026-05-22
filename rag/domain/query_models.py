"""Query pipeline domain models.

`RetrievedChunk` carries search results; `ChatMessage` represents one turn in Redis/local history.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RetrievedChunk:
    """One text chunk returned by dense, BM25, or hybrid retrieval."""

    chunk_id: str
    doc_id: str
    text: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ChatMessage:
    """A single turn in a chat session stored in Redis or local JSON."""

    role: str  # "user" | "assistant"
    content: str
