"""Wire the ingestion pipeline from `Settings`.

Constructs all concrete ingestion and storage dependencies in one place.
"""

from rag.config import Settings
from rag.ingestion.chunker import RecursiveTextChunker
from rag.ingestion.cleaner import MarkdownCleaner
from rag.ingestion.converter import DoclingConverter
from rag.ingestion.embedder import OpenAIEmbeddingService
from rag.ingestion.file_discovery import FileDiscovery
from rag.ingestion.loader import MarkdownDocumentLoader
from rag.ingestion.pipeline import IngestionPipeline
from rag.storage.factory import (
    build_metadata_store,
    build_object_store,
    build_vector_store,
)


def build_ingestion_pipeline(
    settings: Settings,
    *,
    force: bool = False,
) -> IngestionPipeline:
    """Construct a fully wired ingestion pipeline from application settings."""
    return IngestionPipeline(
        discovery=FileDiscovery(),
        converter=DoclingConverter(),
        cleaner=MarkdownCleaner(),
        object_store=build_object_store(settings),
        loader=MarkdownDocumentLoader(),
        chunker=RecursiveTextChunker(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        ),
        embedder=OpenAIEmbeddingService(
            api_key=settings.openai_api_key,
            model=settings.openai_embed_model,
            batch_size=settings.embed_batch_size,
        ),
        vector_store=build_vector_store(settings),
        metadata_store=build_metadata_store(settings),
        force=force,
    )
