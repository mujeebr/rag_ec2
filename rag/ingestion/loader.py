"""Load cleaned Markdown into chunk-ready records.

Produces initial `ChunkRecord` rows (one per document) before text splitting.
"""

from rag.domain.models import ChunkRecord, ConversionResult
from rag.ingestion.protocols import IDocumentLoader


class MarkdownDocumentLoader(IDocumentLoader):
    """Wrap full-document Markdown as a single chunk-ready record."""

    def load(self, conversion: ConversionResult) -> list[ChunkRecord]:
        """Build one ``ChunkRecord`` with title and source metadata."""
        return [
            ChunkRecord(
                chunk_id=f"{conversion.doc_id}__0",
                doc_id=conversion.doc_id,
                text=conversion.markdown,
                metadata={
                    "title": conversion.title,
                    "source": str(conversion.source_path),
                    "source_format": conversion.source_path.suffix.lstrip("."),
                },
            )
        ]
