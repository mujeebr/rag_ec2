"""AWS S3 implementation of `IObjectStore`.

Uploads raw source files under `raw/{doc_id}/` and cleaned Markdown under `markdown/{doc_id}.md`.
"""

from pathlib import Path

import boto3
from loguru import logger

from rag.storage.protocols import IObjectStore


class S3ObjectStore(IObjectStore):
    """Store raw files and Markdown in an S3 bucket."""

    def __init__(self, bucket: str, region: str) -> None:
        """Create an S3 client for the given bucket and AWS region."""
        self._bucket = bucket
        self._client = boto3.client("s3", region_name=region)

    def upload_raw(self, doc_id: str, source_path: str) -> str:
        """Upload the original file to ``raw/{doc_id}/`` and return the S3 key."""
        path = Path(source_path)
        key = f"raw/{doc_id}/{path.name}"
        self._client.upload_file(str(path), self._bucket, key)
        logger.info("Uploaded raw file to s3://{}/{}", self._bucket, key)
        return key

    def upload_markdown(self, doc_id: str, markdown: str) -> str:
        """Upload cleaned Markdown to ``markdown/{doc_id}.md`` and return the key."""
        key = f"markdown/{doc_id}.md"
        self._client.put_object(
            Bucket=self._bucket,
            Key=key,
            Body=markdown.encode("utf-8"),
            ContentType="text/markdown; charset=utf-8",
        )
        logger.info("Uploaded markdown to s3://{}/{}", self._bucket, key)
        return key
