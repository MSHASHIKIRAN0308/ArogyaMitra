"""
Stage 4E: Idempotent Medical Knowledge Ingestion Pipeline.

Embeds prepared chunks using `models/gemini-embedding-001` (1536-dim,
RETRIEVAL_DOCUMENT) and inserts them into Supabase `public.medical_knowledge`
using the backend-only `service_role` client.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from app.core.supabase_client import get_supabase_client
from app.rag.embeddings import generate_embeddings
from app.rag.preparer import PreparedChunk, run_preparation_dry_run


def compute_chunk_hash(chunk: PreparedChunk) -> str:
    dataset = chunk.metadata.get("dataset_name", "")
    raw = f"{dataset}::{chunk.source_url}::{chunk.chunk_index}::{chunk.content}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def fetch_existing_chunk_hashes(client) -> Set[str]:
    """Fetch existing chunk_hash values from `medical_knowledge` for idempotent reruns."""
    existing: Set[str] = set()
    page_size = 1000
    offset = 0

    while True:
        res = (
            client.table("medical_knowledge")
            .select("metadata")
            .range(offset, offset + page_size - 1)
            .execute()
        )
        rows = res.data or []
        for row in rows:
            meta = row.get("metadata") or {}
            if isinstance(meta, dict) and meta.get("chunk_hash"):
                existing.add(str(meta["chunk_hash"]))
        if len(rows) < page_size:
            break
        offset += page_size

    return existing


def ingest_pilot(
    medquad_zip_path: Path,
    pmc_dir: Path,
    medquad_subsets: Optional[Set[str]] = None,
    batch_size: int = 50,
) -> Dict[str, Any]:
    """Run idempotent ingestion for the selected datasets/subsets."""
    client = get_supabase_client()
    if client is None:
        raise RuntimeError("Supabase client is not configured.")

    prep = run_preparation_dry_run(
        medquad_zip_path=medquad_zip_path,
        pmc_dir=pmc_dir,
        medquad_subsets=medquad_subsets,
        return_chunks=True,
    )
    chunks: List[PreparedChunk] = prep["chunks"]

    existing_hashes = fetch_existing_chunk_hashes(client)
    to_insert: List[tuple[PreparedChunk, str]] = []
    skipped_existing = 0

    for chunk in chunks:
        c_hash = compute_chunk_hash(chunk)
        if c_hash in existing_hashes:
            skipped_existing += 1
            continue
        existing_hashes.add(c_hash)
        to_insert.append((chunk, c_hash))

    inserted_by_dataset: Counter = Counter()
    total_inserted = 0
    total_retries = 0
    failed_batches = 0

    for i in range(0, len(to_insert), batch_size):
        batch = to_insert[i : i + batch_size]
        texts = [item[0].content for item in batch]
        try:
            vectors, retries = generate_embeddings(texts, task_type="RETRIEVAL_DOCUMENT")
            total_retries += retries
        except Exception as exc:
            failed_batches += 1
            print(f"Batch {i // batch_size + 1} embedding failed: {type(exc).__name__}")
            continue

        rows = []
        for (chunk, c_hash), vec in zip(batch, vectors):
            meta = dict(chunk.metadata)
            meta["chunk_hash"] = c_hash
            meta["token_count"] = chunk.token_count
            rows.append({
                "title": chunk.title,
                "source_name": chunk.source_name,
                "source_url": chunk.source_url,
                "license": chunk.license,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "embedding": vec,
                "metadata": meta,
            })

        try:
            client.table("medical_knowledge").insert(rows).execute()
            total_inserted += len(rows)
            for chunk, _ in batch:
                ds = chunk.metadata.get("dataset_name", "unknown")
                inserted_by_dataset[ds] += 1
        except Exception as exc:
            failed_batches += 1
            print(f"Batch {i // batch_size + 1} DB insert failed: {type(exc).__name__}")

        time.sleep(20.0)

    return {
        "prepared_chunks": len(chunks),
        "prepared_by_dataset": {
            "PMC_OA": prep["pmc_oa"]["chunks_generated"],
            "MedQuAD": prep["medquad"]["chunks_generated"],
        },
        "skipped_existing": skipped_existing,
        "inserted_total": total_inserted,
        "inserted_by_dataset": dict(inserted_by_dataset),
        "retried_batches": total_retries,
        "failed_batches": failed_batches,
    }


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[3]
    medquad_zip = Path(
        r"C:\Users\HP\.gemini\antigravity\brain\4e1419fa-a881-45c9-ac46-e945d6669e05\.user_uploaded\media_1797348848453_5c09a0a2.zip"
    )
    pmc_path = root / "datasets" / "PMC_OA"
    result = ingest_pilot(
        medquad_zip_path=medquad_zip,
        pmc_dir=pmc_path,
        medquad_subsets={"4_MPlus_Health_Topics_QA"},
        batch_size=12,
    )
    print(json.dumps(result, indent=2))
