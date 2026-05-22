"""Load converted Markdown into chunk-ready records."""

from rag.domain.models import ChunkRecord, ConversionResult
from rag.ingestion.protocols import IDocumentLoader


class MarkdownDocumentLoader(IDocumentLoader):
    def load(self, conversion: ConversionResult) -> list[ChunkRecord]:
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
