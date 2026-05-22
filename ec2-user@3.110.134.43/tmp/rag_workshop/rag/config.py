"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Always resolve .env from repo root (parent of rag/), not the shell cwd.
_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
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
        return bool(self.s3_bucket.strip())

    @property
    def use_dynamodb(self) -> bool:
        return bool(self.dynamodb_table.strip())

    @property
    def use_redis(self) -> bool:
        return bool(self.redis_url.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
