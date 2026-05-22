"""Discover ingestible files under a directory."""

import re
from pathlib import Path

from rag.domain.models import SourceDocument
from rag.ingestion.protocols import IFileDiscovery

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".html", ".htm", ".pptx", ".xlsx", ".md", ".txt"}


def _slugify(name: str) -> str:
    slug = re.sub(r"[^\w\-]+", "-", name.lower()).strip("-")
    return slug or "document"


class FileDiscovery(IFileDiscovery):
    def discover(self, path: Path) -> list[SourceDocument]:
        path = path.resolve()
        if path.is_file():
            return [self._to_source(path, base_dir=path.parent)]

        documents: list[SourceDocument] = []
        for file_path in sorted(path.rglob("*")):
            if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                documents.append(self._to_source(file_path, base_dir=path))
        return documents

    def _to_source(self, file_path: Path, base_dir: Path) -> SourceDocument:
        try:
            rel = file_path.relative_to(base_dir)
            id_source = str(rel.with_suffix(""))
        except ValueError:
            id_source = file_path.stem
        doc_id = _slugify(id_source.replace("/", "-").replace("\\", "-"))
        return SourceDocument(
            path=file_path,
            doc_id=doc_id,
            title=file_path.stem,
            source_format=file_path.suffix.lower().lstrip("."),
        )
