#!/usr/bin/env python3
"""CLI to run the document ingestion pipeline.

Usage: ``python scripts/ingest.py --path ./mydocs [--force]``
Indexes files into Chroma and optionally S3 + DynamoDB.
"""

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger

# Allow running as `python scripts/ingest.py` from repo root
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rag.config import get_settings
from rag.ingestion.factory import build_ingestion_pipeline


def _configure_logging(level: str) -> None:
    """Configure loguru to emit structured logs at the given level."""
    logger.remove()
    logger.add(sys.stderr, level=level)


def main() -> int:
    """Parse CLI args, run ingestion, and return a process exit code."""
    load_dotenv(ROOT / ".env")
    get_settings.cache_clear()

    parser = argparse.ArgumentParser(
        description="Ingest documents: convert, chunk, embed, and index."
    )
    parser.add_argument(
        "--path",
        type=Path,
        required=True,
        help="File or directory containing source documents",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-ingest even when content hash is unchanged",
    )
    args = parser.parse_args()

    settings = get_settings()
    _configure_logging(settings.log_level)

    if not args.path.exists():
        logger.error("Path does not exist: {}", args.path)
        return 1

    if not settings.openai_api_key:
        logger.error("OPENAI_API_KEY is required for embedding")
        return 1

    pipeline = build_ingestion_pipeline(settings, force=args.force)
    results = pipeline.run(args.path)

    ingested = sum(1 for r in results if r.status == "ingested")
    skipped = sum(1 for r in results if r.status == "skipped")
    failed = sum(1 for r in results if r.status == "failed")

    logger.info(
        "Done: ingested={} skipped={} failed={} total={}",
        ingested,
        skipped,
        failed,
        len(results),
    )

    for result in results:
        logger.info(
            "  {} — {} {}",
            result.doc_id,
            result.status,
            result.message or f"chunks={result.chunk_count}",
        )

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
