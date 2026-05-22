"""Convert source documents to Markdown.

Uses Docling for binary formats; reads `.md`/`.txt` directly without conversion.
"""

from pathlib import Path

from loguru import logger

from rag.domain.models import ConversionResult, SourceDocument
from rag.ingestion.protocols import IDocumentConverter


class DoclingConverter(IDocumentConverter):
    """Converts supported formats to Markdown via Docling."""

    def convert(self, document: SourceDocument) -> ConversionResult:
        """Convert ``document`` to Markdown (Docling or plain read)."""
        path = document.path
        suffix = path.suffix.lower()

        if suffix in (".md", ".txt"):
            markdown = path.read_text(encoding="utf-8")
        else:
            markdown = self._convert_with_docling(path)

        logger.info("Converted {} -> markdown ({} chars)", path.name, len(markdown))
        return ConversionResult(
            doc_id=document.doc_id,
            markdown=markdown,
            title=document.title,
            source_path=path,
        )

    def _convert_with_docling(self, path: Path) -> str:
        """Run Docling on a binary office/PDF file and return Markdown."""
        from docling.document_converter import DocumentConverter

        converter = DocumentConverter()
        result = converter.convert(str(path))
        return result.document.export_to_markdown()
