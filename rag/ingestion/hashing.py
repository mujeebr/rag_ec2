"""Content hashing for skip-if-unchanged ingestion.

SHA-256 digest of cleaned Markdown; compared to DynamoDB/local metadata before re-embed.
"""

import hashlib


def content_hash(text: str) -> str:
    """Return a stable SHA-256 hex digest of ``text`` for change detection."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
