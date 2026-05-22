"""Chat history storage protocols."""

from abc import ABC, abstractmethod

from rag.domain.query_models import ChatMessage


class IChatHistoryStore(ABC):
    @abstractmethod
    def get_messages(self, session_id: str, limit: int) -> list[ChatMessage]:
        """Return recent messages oldest-first."""

    @abstractmethod
    def append(self, session_id: str, message: ChatMessage) -> None:
        """Append a message and trim to configured max turns."""

    @abstractmethod
    def clear(self, session_id: str) -> None:
        """Remove all messages for a session."""
