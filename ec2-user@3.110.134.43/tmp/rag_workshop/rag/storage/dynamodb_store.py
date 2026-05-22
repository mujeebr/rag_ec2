"""AWS DynamoDB metadata store implementation."""

import boto3
from botocore.exceptions import ClientError
from loguru import logger

from rag.domain.models import DocumentMetadata
from rag.storage.protocols import IMetadataStore


class DynamoDBMetadataStore(IMetadataStore):
    def __init__(self, table_name: str, region: str) -> None:
        self._table_name = table_name
        self._resource = boto3.resource("dynamodb", region_name=region)
        self._table = self._resource.Table(table_name)

    def get(self, doc_id: str) -> DocumentMetadata | None:
        try:
            response = self._table.get_item(Key={"doc_id": doc_id})
        except ClientError as exc:
            logger.error("DynamoDB get_item failed for {}: {}", doc_id, exc)
            raise

        item = response.get("Item")
        if not item:
            return None

        return DocumentMetadata(
            doc_id=item["doc_id"],
            s3_key=item.get("s3_key", ""),
            source=item.get("source", ""),
            title=item.get("title", ""),
            content_hash=item.get("hash", ""),
            chunk_count=int(item.get("chunk_count", 0)),
            ingested_at=item.get("ingested_at", ""),
        )

    def save(self, metadata: DocumentMetadata) -> None:
        self._table.put_item(Item=metadata.to_dict())
        logger.info("Saved metadata for doc_id={}", metadata.doc_id)

    def get_content_hash(self, doc_id: str) -> str | None:
        meta = self.get(doc_id)
        return meta.content_hash if meta else None
