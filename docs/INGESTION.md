# Data Ingestion — Testing Guide

## Prerequisites

```bash
cd /Users/mac/Downloads/rag_workshop
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Set OPENAI_API_KEY in .env
```

For **local-only** testing (no AWS), leave `S3_BUCKET` and `DYNAMODB_TABLE` empty. Files land under `./data/`.

## Run ingestion

```bash
# Single file or directory
python scripts/ingest.py --path ./docs

# Force re-index even if content hash unchanged
python scripts/ingest.py --path ./docs --force
```

## What happens per document

1. **Discover** supported files (PDF, DOCX, HTML, MD, TXT, …)
2. **Convert** via Docling (MD/TXT read directly)
3. **Clean** Markdown whitespace
4. **Store** raw + markdown (`./data/` locally or S3)
5. **Chunk** with recursive splitter (default 1000 / 150)
6. **Embed** with OpenAI `text-embedding-3-small` (batched)
7. **Index** in Chroma (`./data/chroma` by default)
8. **Record** metadata in `./data/metadata.json` or DynamoDB

## Run unit tests

```bash
pytest tests/ -v
```

## AWS mode

Set in `.env`:

```
S3_BUCKET=your-bucket
DYNAMODB_TABLE=rag-doc-metadata
AWS_REGION=ap-south-1
```

Ensure IAM credentials are configured (`aws configure` or instance role).

## Architecture (SOLID)

| Principle | How |
|-----------|-----|
| **S** | Each class has one job (`DoclingConverter`, `RecursiveTextChunker`, …) |
| **O** | Swap implementations via protocols without changing `IngestionPipeline` |
| **L** | All stores honor `IObjectStore`, `IMetadataStore`, `IVectorStore` |
| **I** | Small interfaces in `protocols.py` per concern |
| **D** | `IngestionPipeline` depends on abstractions; `factory.py` wires concretions |
