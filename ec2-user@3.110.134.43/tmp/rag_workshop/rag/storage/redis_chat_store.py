"""Redis-backed chat history."""

import json

import redis

from rag.domain.query_models import ChatMessage
from rag.storage.chat_protocols import IChatHistoryStore


class RedisChatHistoryStore(IChatHistoryStore):
    def __init__(self, redis_url: str, max_turns: int = 10) -> None:
        self._client = redis.from_url(redis_url, decode_responses=True)
        self._max_messages = max_turns * 2

    def _key(self, session_id: str) -> str:
        return f"rag:chat:{session_id}"

    def get_messages(self, session_id: str, limit: int) -> list[ChatMessage]:
        raw = self._client.lrange(self._key(session_id), -limit, -1)
        return [
            ChatMessage(role=m["role"], content=m["content"])
            for m in (json.loads(item) for item in raw)
        ]

    def append(self, session_id: str, message: ChatMessage) -> None:
        key = self._key(session_id)
        payload = json.dumps({"role": message.role, "content": message.content})
        pipe = self._client.pipeline()
        pipe.rpush(key, payload)
        pipe.ltrim(key, -self._max_messages, -1)
        pipe.execute()

    def clear(self, session_id: str) -> None:
        self._client.delete(self._key(session_id))
