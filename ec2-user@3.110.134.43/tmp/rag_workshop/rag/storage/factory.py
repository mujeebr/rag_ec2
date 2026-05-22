"""Factory functions to wire storage implementations from settings."""

from pathlib import Path

from rag.config import Settings
from rag.storage.chroma_store import ChromaVectorStore
from rag.storage.dynamodb_store import DynamoDBMetadataStore
from rag.storage.local_metadata_store import LocalMetadataStore
from rag.storage.local_store import LocalObjectStore
from rag.storage.chat_protocols import IChatHistoryStore
from rag.storage.local_chat_store import LocalChatHistoryStore
from rag.storage.protocols import IMetadataStore, IObjectStore, IVectorStore
from rag.storage.redis_chat_store import RedisChatHistoryStore
from rag.storage.s3_store import S3ObjectStore


def build_object_store(settings: Settings) -> IObjectStore:
    if settings.use_cloud_storage:
        return S3ObjectStore(bucket=settings.s3_bucket, region=settings.aws_region)
    base = Path(settings.local_data_dir)
    return LocalObjectStore(base_dir=base)


def build_metadata_store(settings: Settings) -> IMetadataStore:
    if settings.use_dynamodb:
        return DynamoDBMetadataStore(
            table_name=settings.dynamodb_table,
            region=settings.aws_region,
        )
    path = Path(settings.local_data_dir) / "metadata.json"
    return LocalMetadataStore(path=path)


def build_vector_store(settings: Settings) -> IVectorStore:
    return ChromaVectorStore(settings=settings)


def build_chat_history_store(settings: Settings) -> IChatHistoryStore:
    if settings.use_redis:
        return RedisChatHistoryStore(
            redis_url=settings.redis_url,
            max_turns=settings.max_history_turns,
        )
    sessions_dir = Path(settings.local_data_dir) / "sessions"
    return LocalChatHistoryStore(
        base_dir=sessions_dir,
        max_turns=settings.max_history_turns,
    )
