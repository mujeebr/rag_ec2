"""Application configuration from environment variables.

Loads settings from the repo-root `.env` via Pydantic `BaseSettings`.
Controls OpenAI models, AWS resources (S3, DynamoDB), Chroma, Redis, and chunking.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Always resolve .env from repo root (parent of rag/), not the shell cwd.
_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    """Environment-driven configuration for ingestion, retrieval, and the chat app."""

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str = ""
    openai_chat_model: str = "gpt-4o"
    openai_embed_model: str = "text-embedding-3-small"
    embed_batch_size: int = 100

    retriever_top_k: int = 20
    rerank_top_k: int = 5
    use_llm_rerank: bool = False
    max_history_turns: int = 10

    redis_url: str = ""

    aws_region: str = "ap-south-1"
    s3_bucket: str = ""
    dynamodb_table: str = ""

    chroma_host: str = "localhost"
    chroma_port: int = 8000
    chroma_collection: str = "rag_documents"
    chroma_persist_dir: str = "./data/chroma"

    chunk_size: int = 1000
    chunk_overlap: int = 150
    local_data_dir: str = "./data"

    log_level: str = "INFO"

    @property
    def use_cloud_storage(self) -> bool:
        """True when ``S3_BUCKET`` is set (use S3 instead of local disk)."""
        return bool(self.s3_bucket.strip())

    @property
    def use_dynamodb(self) -> bool:
        """True when ``DYNAMODB_TABLE`` is set (use DynamoDB instead of JSON)."""
        return bool(self.dynamodb_table.strip())

    @property
    def use_redis(self) -> bool:
        """True when ``REDIS_URL`` is set (use Redis instead of local sessions)."""
        return bool(self.redis_url.strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings (reload after changing `.env`)."""
    return Settings()
