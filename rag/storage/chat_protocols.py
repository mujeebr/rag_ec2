"""Chat history storage abstraction.

`IChatHistoryStore` is implemented by Redis (ElastiCache) in production and JSON files locally.
"""

from abc import ABC, abstractmethod

from rag.domain.query_models import ChatMessage


class IChatHistoryStore(ABC):
    """Persist multi-turn chat history keyed by Streamlit session id."""

    @abstractmethod
    def get_messages(self, session_id: str, limit: int) -> list[ChatMessage]:
        """Return recent messages oldest-first."""

    @abstractmethod
    def append(self, session_id: str, message: ChatMessage) -> None:
        """Append a message and trim to configured max turns."""

    @abstractmethod
    def clear(self, session_id: str) -> None:
        """Remove all messages for a session."""
