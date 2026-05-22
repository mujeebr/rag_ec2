"""Split documents into overlapping text chunks.

Wraps LangChain `RecursiveCharacterTextSplitter` with workshop default sizes from settings.
"""

from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.domain.models import ChunkRecord
from rag.ingestion.protocols import ITextChunker


class RecursiveTextChunker(ITextChunker):
    """Split long text into overlapping chunks for embedding."""

    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 150) -> None:
        """Configure the LangChain text splitter with size and overlap."""
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
        )

    def chunk(self, records: list[ChunkRecord]) -> list[ChunkRecord]:
        """Split each record's text into numbered sub-chunks."""
        chunked: list[ChunkRecord] = []
        for record in records:
            parts = self._splitter.split_text(record.text)
            for index, text in enumerate(parts):
                chunked.append(
                    ChunkRecord(
                        chunk_id=f"{record.doc_id}__{index}",
                        doc_id=record.doc_id,
                        text=text,
                        metadata={**record.metadata, "chunk_index": index},
                    )
                )
        return chunked
