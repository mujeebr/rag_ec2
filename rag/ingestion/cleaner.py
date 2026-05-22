"""Normalize and clean converted Markdown.

Collapses excessive blank lines and trailing whitespace before hashing and storage.
"""

import re

from rag.ingestion.protocols import IMarkdownCleaner


class MarkdownCleaner(IMarkdownCleaner):
    """Normalize whitespace in converted Markdown before storage and hashing."""

    def clean(self, markdown: str) -> str:
        """Collapse extra blank lines and strip trailing spaces per line."""
        text = markdown.replace("\r\n", "\n")
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]+\n", "\n", text)
        return text.strip()
