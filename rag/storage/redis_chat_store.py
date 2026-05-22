"""Redis-backed chat history for Streamlit sessions.

Stores JSON messages in a list per session (`rag:chat:{session_id}`); supports TLS (`rediss://`).
"""

import json
import ssl
from typing import Any

import redis

from rag.domain.query_models import ChatMessage
from rag.storage.chat_protocols import IChatHistoryStore


class RedisChatHistoryStore(IChatHistoryStore):
    """Store chat messages in a Redis list per Streamlit session."""

    def __init__(self, redis_url: str, max_turns: int = 10) -> None:
        """Connect to Redis (or ElastiCache) and cap history to ``max_turns``."""
        kwargs: dict[str, Any] = {"decode_responses": True}
        if redis_url.startswith("rediss://"):
            # ElastiCache TLS: verify server cert without custom CA bundle
            kwargs["ssl_cert_reqs"] = ssl.CERT_NONE
        self._client = redis.from_url(redis_url, **kwargs)
        self._max_messages = max_turns * 2

    def _key(self, session_id: str) -> str:
        """Build the Redis list key for a session."""
        return f"rag:chat:{session_id}"

    def get_messages(self, session_id: str, limit: int) -> list[ChatMessage]:
        """Return up to ``limit`` recent messages, oldest first."""
        raw = self._client.lrange(self._key(session_id), -limit, -1)
        return [
            ChatMessage(role=m["role"], content=m["content"])
            for m in (json.loads(item) for item in raw)
        ]

    def append(self, session_id: str, message: ChatMessage) -> None:
        """Push a message and trim the list to the configured max length."""
        key = self._key(session_id)
        payload = json.dumps({"role": message.role, "content": message.content})
        pipe = self._client.pipeline()
        pipe.rpush(key, payload)
        pipe.ltrim(key, -self._max_messages, -1)
        pipe.execute()

    def clear(self, session_id: str) -> None:
        """Delete all messages for the given session."""
        self._client.delete(self._key(session_id))
