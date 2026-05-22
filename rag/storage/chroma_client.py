"""ChromaDB client and collection factory.

Uses `HttpClient` when `CHROMA_HOST` is remote (Docker/EC2) or `PersistentClient` for local disk.
Client version must match the Chroma server image (`chromadb==0.6.3`).
"""

import chromadb
from chromadb import Collection
from chromadb.config import Settings as ChromaSettings

from rag.config import Settings


def get_chroma_collection(settings: Settings) -> Collection:
    """Connect to Chroma (HTTP or persistent) and return the configured collection."""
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
