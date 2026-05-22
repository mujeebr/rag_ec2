"""Ingestion pipeline orchestrator.

Runs discover → convert → clean → S3 → chunk → embed → Chroma → DynamoDB for each document.
"""

from pathlib import Path

from loguru import logger

from rag.domain.models import DocumentMetadata, IngestionResult, SourceDocument
from rag.ingestion.hashing import content_hash
from rag.ingestion.protocols import (
    IDocumentConverter,
    IDocumentLoader,
    IEmbeddingService,
    IFileDiscovery,
    IMarkdownCleaner,
    ITextChunker,
)
from rag.storage.protocols import IMetadataStore, IObjectStore, IVectorStore


class IngestionPipeline:
    """
    Coordinates the ingestion flow:
    discover -> convert -> clean -> store -> load -> chunk -> embed -> index -> metadata.
    """

    def __init__(
        self,
        discovery: IFileDiscovery,
        converter: IDocumentConverter,
        cleaner: IMarkdownCleaner,
        object_store: IObjectStore,
        loader: IDocumentLoader,
        chunker: ITextChunker,
        embedder: IEmbeddingService,
        vector_store: IVectorStore,
        metadata_store: IMetadataStore,
        *,
        force: bool = False,
    ) -> None:
        """Inject all pipeline steps; set ``force=True`` to skip hash-based skip."""
        self._discovery = discovery
        self._converter = converter
        self._cleaner = cleaner
        self._object_store = object_store
        self._loader = loader
        self._chunker = chunker
        self._embedder = embedder
        self._vector_store = vector_store
        self._metadata_store = metadata_store
        self._force = force

    def run(self, input_path: Path) -> list[IngestionResult]:
        """Ingest all documents discovered under ``input_path``."""
        documents = self._discovery.discover(input_path)
        logger.info("Discovered {} document(s) under {}", len(documents), input_path)

        results: list[IngestionResult] = []
        for document in documents:
            results.append(self._ingest_one(document))
        return results

    def _ingest_one(self, document: SourceDocument) -> IngestionResult:
        """Convert, store, chunk, embed, and index a single source document."""
        doc_id = document.doc_id
        try:
            conversion = self._converter.convert(document)
            cleaned = self._cleaner.clean(conversion.markdown)
            digest = content_hash(cleaned)

            if not self._force:
                existing_hash = self._metadata_store.get_content_hash(doc_id)
                if existing_hash == digest:
                    logger.info("Skipping {} — content unchanged", doc_id)
                    return IngestionResult(
                        doc_id=doc_id,
                        status="skipped",
                        message="content hash unchanged",
                    )

            raw_key = self._object_store.upload_raw(doc_id, str(document.path))
            md_key = self._object_store.upload_markdown(doc_id, cleaned)

            conversion_with_clean = type(conversion)(
                doc_id=conversion.doc_id,
                markdown=cleaned,
                title=conversion.title,
                source_path=conversion.source_path,
            )

            records = self._loader.load(conversion_with_clean)
            chunks = self._chunker.chunk(records)

            if not chunks:
                return IngestionResult(
                    doc_id=doc_id,
                    status="failed",
                    message="no chunks produced",
                )

            self._vector_store.delete_by_doc_id(doc_id)
            embeddings = self._embedder.embed(chunks)
            written = self._vector_store.upsert(chunks, embeddings)

            metadata = DocumentMetadata(
                doc_id=doc_id,
                s3_key=md_key,
                source=raw_key,
                title=conversion.title,
                content_hash=digest,
                chunk_count=written,
            )
            self._metadata_store.save(metadata)

            logger.info(
                "Ingested doc_id={} chunks={} md_key={}",
                doc_id,
                written,
                md_key,
            )
            return IngestionResult(
                doc_id=doc_id,
                status="ingested",
                chunk_count=written,
            )

        except Exception as exc:
            logger.exception("Failed to ingest {}", doc_id)
            return IngestionResult(
                doc_id=doc_id,
                status="failed",
                message=str(exc),
            )
