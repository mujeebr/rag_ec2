"""Markdown normalization and cleanup."""

import re

from rag.ingestion.protocols import IMarkdownCleaner


class MarkdownCleaner(IMarkdownCleaner):
    def clean(self, markdown: str) -> str:
        text = markdown.replace("\r\n", "\n")
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]+\n", "\n", text)
        return text.strip()
