"""Shared Chroma client/collection factory."""

import chromadb
from chromadb import Collection
from chromadb.config import Settings as ChromaSettings

from rag.config import Settings


def get_chroma_collection(settings: Settings) -> Collection:
    host = settings.chroma_host
    if host and host not in ("localhost", "127.0.0.1"):
        client = chromadb.HttpClient(host=host, port=settings.chroma_port)
    else:
        client = chromadb.PersistentClient(
            path=settings.chroma_persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return client.get_or_create_collection(
        name=settings.chroma_collection,
        metadata={"hnsw:space": "cosine"},
    )
