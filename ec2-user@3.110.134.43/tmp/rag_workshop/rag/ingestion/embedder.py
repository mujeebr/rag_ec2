"""OpenAI embedding service with batched requests and retries."""

from typing import Sequence

from langchain_openai import OpenAIEmbeddings
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from rag.domain.models import ChunkRecord
from rag.ingestion.protocols import IEmbeddingService


class OpenAIEmbeddingService(IEmbeddingService):
    def __init__(
        self,
        api_key: str,
        model: str = "text-embedding-3-small",
        batch_size: int = 100,
    ) -> None:
        self._batch_size = batch_size
        self._client = OpenAIEmbeddings(
            api_key=api_key,
            model=model,
        )

    def embed(self, chunks: Sequence[ChunkRecord]) -> list[list[float]]:
        texts = [c.text for c in chunks]
        all_vectors: list[list[float]] = []

        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            vectors = self._embed_batch(batch)
            all_vectors.extend(vectors)
            logger.debug(
                "Embedded batch {}-{} of {}",
                start,
                start + len(batch),
                len(texts),
            )

        return all_vectors

    @retry(wait=wait_exponential(min=1, max=60), stop=stop_after_attempt(5))
    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        return self._client.embed_documents(texts)
