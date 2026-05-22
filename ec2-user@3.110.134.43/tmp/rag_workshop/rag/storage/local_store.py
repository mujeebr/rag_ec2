"""Local filesystem object store for development and testing."""

import shutil
from pathlib import Path

from loguru import logger

from rag.storage.protocols import IObjectStore


class LocalObjectStore(IObjectStore):
    def __init__(self, base_dir: Path) -> None:
        self._raw_dir = base_dir / "raw"
        self._markdown_dir = base_dir / "markdown"
        self._raw_dir.mkdir(parents=True, exist_ok=True)
        self._markdown_dir.mkdir(parents=True, exist_ok=True)

    def upload_raw(self, doc_id: str, source_path: str) -> str:
        src = Path(source_path)
        dest_dir = self._raw_dir / doc_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / src.name
        shutil.copy2(src, dest)
        key = f"raw/{doc_id}/{src.name}"
        logger.info("Copied raw file to {}", dest)
        return key

    def upload_markdown(self, doc_id: str, markdown: str) -> str:
        dest = self._markdown_dir / f"{doc_id}.md"
        dest.write_text(markdown, encoding="utf-8")
        key = f"markdown/{doc_id}.md"
        logger.info("Wrote markdown to {}", dest)
        return key
