"""JSON-file chat history for local development.

One file per session under `data/sessions/` when `REDIS_URL` is not set.
"""

import json
from pathlib import Path

from rag.domain.query_models import ChatMessage
from rag.storage.chat_protocols import IChatHistoryStore


class LocalChatHistoryStore(IChatHistoryStore):
    """Store chat messages in one JSON file per session on disk."""

    def __init__(self, base_dir: Path, max_turns: int = 10) -> None:
        """Create the sessions directory and set the max turn window."""
        self._base_dir = base_dir
        self._base_dir.mkdir(parents=True, exist_ok=True)
        self._max_messages = max_turns * 2  # user + assistant per turn

    def _path(self, session_id: str) -> Path:
        """Return a filesystem-safe JSON path for the session."""
        safe_id = "".join(c if c.isalnum() or c in "-_" else "_" for c in session_id)
        return self._base_dir / f"{safe_id}.json"

    def get_messages(self, session_id: str, limit: int) -> list[ChatMessage]:
        """Return up to ``limit`` recent messages, oldest first."""
        path = self._path(session_id)
        if not path.exists():
            return []
        data = json.loads(path.read_text(encoding="utf-8"))
        messages = [ChatMessage(role=m["role"], content=m["content"]) for m in data]
        return messages[-limit:]

    def append(self, session_id: str, message: ChatMessage) -> None:
        """Append a message and rewrite the session file with trimmed history."""
        messages = self.get_messages(session_id, limit=self._max_messages)
        messages.append(message)
        trimmed = messages[-self._max_messages :]
        payload = [{"role": m.role, "content": m.content} for m in trimmed]
        self._path(session_id).write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )

    def clear(self, session_id: str) -> None:
        """Delete the session JSON file if it exists."""
        path = self._path(session_id)
        if path.exists():
            path.unlink()
