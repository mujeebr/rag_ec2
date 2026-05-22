"""Storage factory functions.

Selects cloud vs local implementations based on `Settings.use_cloud_storage`, `use_dynamodb`, `use_redis`.
"""

from pathlib import Path

from rag.config import Settings
from rag.storage.chat_protocols import IChatHistoryStore
from rag.storage.chroma_store import ChromaVectorStore
from rag.storage.dynamodb_store import DynamoDBMetadataStore
from rag.storage.local_chat_store import LocalChatHistoryStore
from rag.storage.local_metadata_store import LocalMetadataStore
from rag.storage.local_store import LocalObjectStore
from rag.storage.protocols import IMetadataStore, IObjectStore, IVectorStore
from rag.storage.redis_chat_store import RedisChatHistoryStore
from rag.storage.s3_store import S3ObjectStore


def build_object_store(settings: Settings) -> IObjectStore:
    """Return S3 or local filesystem store based on ``S3_BUCKET``."""
    if settings.use_cloud_storage:
        return S3ObjectStore(bucket=settings.s3_bucket, region=settings.aws_region)
    base = Path(settings.local_data_dir)
    return LocalObjectStore(base_dir=base)


def build_metadata_store(settings: Settings) -> IMetadataStore:
    """Return DynamoDB or local JSON metadata store."""
    if settings.use_dynamodb:
        return DynamoDBMetadataStore(
            table_name=settings.dynamodb_table,
            region=settings.aws_region,
        )
    path = Path(settings.local_data_dir) / "metadata.json"
    return LocalMetadataStore(path=path)


def build_vector_store(settings: Settings) -> IVectorStore:
    """Return the Chroma-backed vector store."""
    return ChromaVectorStore(settings=settings)


def build_chat_history_store(settings: Settings) -> IChatHistoryStore:
    """Return Redis or local JSON chat history store."""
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
