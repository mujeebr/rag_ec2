"""Unit tests for ingestion components and pipeline behavior.

Covers file discovery, chunking, content-hash skip logic, and successful ingest path.
"""

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from rag.domain.models import (
    ChunkRecord,
    ConversionResult,
    SourceDocument,
)
from rag.ingestion.chunker import RecursiveTextChunker
from rag.ingestion.cleaner import MarkdownCleaner
from rag.ingestion.file_discovery import FileDiscovery
from rag.ingestion.hashing import content_hash
from rag.ingestion.pipeline import IngestionPipeline


@pytest.fixture
def sample_md(tmp_path: Path) -> Path:
    """Create a temporary Markdown file for ingestion tests."""
    doc = tmp_path / "sample.md"
    doc.write_text("# Hello\n\nWorld.\n", encoding="utf-8")
    return doc


def test_file_discovery_single_file(sample_md: Path) -> None:
    """A single file path yields one SourceDocument with expected id."""
    discovery = FileDiscovery()
    docs = discovery.discover(sample_md)
    assert len(docs) == 1
    assert docs[0].doc_id == "sample"
    assert docs[0].source_format == "md"


def test_markdown_cleaner_collapses_blank_lines() -> None:
    """Cleaner removes extra blank lines and trailing spaces."""
    cleaner = MarkdownCleaner()
    raw = "Line one\n\n\n\nLine two  \n"
    assert cleaner.clean(raw) == "Line one\n\nLine two"


def test_recursive_chunker_splits_long_text() -> None:
    """Long text is split into multiple chunks with the same doc_id."""
    chunker = RecursiveTextChunker(chunk_size=50, chunk_overlap=10)
    record = ChunkRecord(
        chunk_id="doc__0",
        doc_id="doc",
        text=" ".join(["word"] * 100),
        metadata={},
    )
    chunks = chunker.chunk([record])
    assert len(chunks) > 1
    assert all(c.doc_id == "doc" for c in chunks)


def test_content_hash_is_stable() -> None:
    """Same input always produces the same SHA-256 digest."""
    assert content_hash("abc") == content_hash("abc")
    assert content_hash("abc") != content_hash("abcd")


def test_pipeline_skips_unchanged_content(sample_md: Path) -> None:
    """Pipeline returns skipped when stored hash matches cleaned content."""
    discovery = MagicMock()
    discovery.discover.return_value = [
        SourceDocument(
            path=sample_md,
            doc_id="sample",
            title="sample",
            source_format="md",
        )
    ]

    converter = MagicMock()
    converter.convert.return_value = ConversionResult(
        doc_id="sample",
        markdown="# Hello\n\nWorld.",
        title="sample",
        source_path=sample_md,
    )

    metadata_store = MagicMock()
    digest = content_hash("# Hello\n\nWorld.")
    metadata_store.get_content_hash.return_value = digest

    pipeline = IngestionPipeline(
        discovery=discovery,
        converter=converter,
        cleaner=MarkdownCleaner(),
        object_store=MagicMock(),
        loader=MagicMock(),
        chunker=MagicMock(),
        embedder=MagicMock(),
        vector_store=MagicMock(),
        metadata_store=metadata_store,
    )

    results = pipeline.run(sample_md)
    assert results[0].status == "skipped"
    metadata_store.save.assert_not_called()


def test_pipeline_ingests_new_document(sample_md: Path) -> None:
    """Pipeline indexes a new document and saves metadata."""
    discovery = MagicMock()
    discovery.discover.return_value = [
        SourceDocument(
            path=sample_md,
            doc_id="sample",
            title="sample",
            source_format="md",
        )
    ]

    markdown = "# Hello\n\nWorld."
    converter = MagicMock()
    converter.convert.return_value = ConversionResult(
        doc_id="sample",
        markdown=markdown,
        title="sample",
        source_path=sample_md,
    )

    loader = MagicMock()
    loader.load.return_value = [
        ChunkRecord(chunk_id="sample__0", doc_id="sample", text=markdown, metadata={})
    ]

    chunker = MagicMock()
    chunks = [
        ChunkRecord(chunk_id="sample__0", doc_id="sample", text=markdown, metadata={})
    ]
    chunker.chunk.return_value = chunks

    embedder = MagicMock()
    embedder.embed.return_value = [[0.1, 0.2]]

    vector_store = MagicMock()
    vector_store.upsert.return_value = 1

    metadata_store = MagicMock()
    metadata_store.get_content_hash.return_value = None

    pipeline = IngestionPipeline(
        discovery=discovery,
        converter=converter,
        cleaner=MarkdownCleaner(),
        object_store=MagicMock(),
        loader=loader,
        chunker=chunker,
        embedder=embedder,
        vector_store=vector_store,
        metadata_store=metadata_store,
    )

    results = pipeline.run(sample_md)
    assert results[0].status == "ingested"
    assert results[0].chunk_count == 1
    vector_store.delete_by_doc_id.assert_called_once_with("sample")
    metadata_store.save.assert_called_once()
