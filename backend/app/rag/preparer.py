"""
Stage 4D: Cleaning, Normalization, Deduplication & Chunking Preparation.

Prepares both MedQuAD (from ZIP) and PMC Open Access (from datasets/PMC_OA/)
for ingestion into Supabase `medical_knowledge` without modifying the database
or generating bulk embeddings during dry run.
"""

from __future__ import annotations

import hashlib
import json
import re
import statistics
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.rag.embeddings import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL


@dataclass
class PreparedChunk:
    """Normalized chunk ready for embedding and Supabase `medical_knowledge` ingestion."""

    title: str
    source_name: str
    source_url: str
    license: str
    chunk_index: int
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    token_count: int = 0


def estimate_tokens(text: str) -> int:
    """Deterministic token estimate (~1.3 tokens per whitespace-delimited word)."""
    words = len(text.split())
    return max(1, int(round(words * 1.3))) if words else 0


def clean_text(text: str) -> str:
    """Normalize whitespace, remove control chars, and preserve readable paragraphs."""
    if not text:
        return ""
    # Remove non-printable control characters except newlines/tabs
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    # Collapse horizontal whitespace
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    # Collapse 3+ newlines into 2
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def chunk_text_with_overlap(
    text: str,
    target_min_tokens: int = 500,
    target_max_tokens: int = 800,
    overlap_tokens: int = 100,
    header_prefix: str = "",
) -> List[str]:
    """
    Split text into ~500-800 token chunks with ~100-token overlap.
    Preserves paragraph/sentence boundaries where possible.
    """
    cleaned = clean_text(text)
    if not cleaned:
        return []

    full_text = f"{header_prefix}{cleaned}" if header_prefix else cleaned
    if estimate_tokens(full_text) <= target_max_tokens:
        return [full_text]

    words = cleaned.split()
    # Convert token targets to approximate word counts (words ~= tokens / 1.3)
    prefix_words = len(header_prefix.split()) if header_prefix else 0
    max_body_words = max(120, int(target_max_tokens / 1.3) - prefix_words)
    overlap_words = max(20, int(overlap_tokens / 1.3))

    chunks: List[str] = []
    start = 0
    total_words = len(words)

    while start < total_words:
        end = min(total_words, start + max_body_words)
        segment = " ".join(words[start:end]).strip()
        if segment:
            chunk = f"{header_prefix}{segment}" if header_prefix else segment
            # Merge tiny trailing tail (< 120 tokens) into previous chunk if reasonable
            if (
                chunks
                and end == total_words
                and estimate_tokens(segment) < 120
                and estimate_tokens(chunks[-1]) + estimate_tokens(segment) <= target_max_tokens + 120
            ):
                chunks[-1] = f"{chunks[-1]} {segment}".strip()
            else:
                chunks.append(chunk)
        if end >= total_words:
            break
        start = max(start + 1, end - overlap_words)

    return chunks


def _extract_pmc_sections(xml_bytes: bytes) -> List[str]:
    """Extract abstract and body sections from a JATS XML article."""
    root = ET.fromstring(xml_bytes)
    parts: List[str] = []

    # Abstract
    for abstract in root.findall(".//article-meta/abstract"):
        abs_text = clean_text(" ".join(abstract.itertext()))
        if abs_text:
            parts.append(f"Abstract:\n{abs_text}")

    # Body sections (skip reference lists, acknowledgements, footnotes)
    body = root.find(".//body")
    if body is not None:
        for sec in body.findall("./sec"):
            sec_title = clean_text(" ".join(sec.find("title").itertext())) if sec.find("title") is not None else ""
            # Collect paragraph texts directly & recursively inside this section, excluding tables
            paras: List[str] = []
            for p in sec.findall(".//p"):
                p_text = clean_text(" ".join(p.itertext()))
                if p_text:
                    paras.append(p_text)
            if paras:
                block = "\n".join(paras)
                if sec_title:
                    parts.append(f"{sec_title}:\n{block}")
                else:
                    parts.append(block)

        # Fallback if body has top-level <p> without <sec>
        if not parts or (len(parts) == 1 and parts[0].startswith("Abstract:")):
            top_paras = [clean_text(" ".join(p.itertext())) for p in body.findall("./p")]
            top_paras = [p for p in top_paras if p]
            if top_paras:
                parts.append("\n".join(top_paras))

    return parts


def run_preparation_dry_run(
    medquad_zip_path: Path,
    pmc_dir: Path,
    medquad_subsets: Optional[set[str]] = None,
    return_chunks: bool = False,
) -> Dict[str, Any]:
    """
    Inspect, clean, deduplicate, and chunk MedQuAD and PMC OA datasets in memory.
    Does NOT generate bulk embeddings or write to Supabase.
    """
    medquad_inspected = 0
    medquad_rejected = Counter()
    medquad_cleaned = 0
    medquad_duplicates = 0

    pmc_inspected = 0
    pmc_rejected = Counter()
    pmc_cleaned = 0
    pmc_duplicates = 0

    license_counts = Counter()
    seen_hashes: Dict[str, str] = {}
    all_chunks: List[PreparedChunk] = []

    # 1. Process MedQuAD ZIP
    with zipfile.ZipFile(medquad_zip_path, "r") as zf:
        xml_names = [n for n in zf.namelist() if n.endswith(".xml") and "__MACOSX" not in n]
        for xml_name in xml_names:
            subset = xml_name.split("/")[1] if "/" in xml_name else "MedQuAD"
            if medquad_subsets is not None and subset not in medquad_subsets:
                continue
            try:
                raw_xml = zf.read(xml_name)
                root = ET.fromstring(raw_xml)
            except Exception:
                medquad_inspected += 1
                medquad_rejected["invalid XML"] += 1
                continue

            source_name = root.attrib.get("source", subset)
            source_url = root.attrib.get("url", "")
            focus = clean_text(root.findtext("Focus") or "")

            for qa in root.findall(".//QAPair"):
                medquad_inspected += 1
                question = clean_text(" ".join((qa.find("Question").itertext() if qa.find("Question") is not None else [])))
                answer = clean_text(" ".join((qa.find("Answer").itertext() if qa.find("Answer") is not None else [])))

                if not answer:
                    medquad_rejected["empty answer (copyright-redacted subset)"] += 1
                    continue
                if not question:
                    medquad_rejected["empty question"] += 1
                    continue

                combined = f"Topic: {focus}\nQuestion: {question}\n\nAnswer: {answer}" if focus else f"Question: {question}\n\nAnswer: {answer}"
                dedup_key = hashlib.sha256(f"MedQuAD::{source_url}::{combined.lower()}".encode("utf-8")).hexdigest()
                if dedup_key in seen_hashes:
                    medquad_duplicates += 1
                    continue
                seen_hashes[dedup_key] = source_url

                medquad_cleaned += 1
                license_str = "CC BY 4.0"
                license_counts[f"MedQuAD ({license_str})"] += 1

                title = focus or question[:100]
                prefix = f"Topic: {focus}\nQuestion: {question}\n\n" if focus else f"Question: {question}\n\n"
                if estimate_tokens(combined) <= 800:
                    chunk_texts = [combined]
                else:
                    chunk_texts = chunk_text_with_overlap(answer, header_prefix=prefix)

                for idx, c_text in enumerate(chunk_texts):
                    all_chunks.append(
                        PreparedChunk(
                            title=title,
                            source_name=f"NIH MedQuAD ({source_name})",
                            source_url=source_url,
                            license=license_str,
                            chunk_index=idx,
                            content=c_text,
                            token_count=estimate_tokens(c_text),
                            metadata={
                                "dataset_name": "MedQuAD",
                                "subset": subset,
                                "focus": focus,
                            },
                        )
                    )

    # 2. Process PMC OA
    manifest = json.loads((pmc_dir / "manifest.json").read_text(encoding="utf-8"))
    downloaded_entries = [e for e in manifest.get("entries", []) if e.get("download_status") == "downloaded"]

    for entry in downloaded_entries:
        pmc_inspected += 1
        pmcid = entry.get("pmcid", "")
        lic = entry.get("license", "")
        if lic not in ("CC BY", "CC0"):
            pmc_rejected[f"disallowed license ({lic})"] += 1
            continue

        xml_path = pmc_dir / entry["xml_file"]
        meta_path = pmc_dir / entry["metadata_file"]
        if not xml_path.exists() or not meta_path.exists():
            pmc_rejected["missing XML or JSON file"] += 1
            continue

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        sections = _extract_pmc_sections(xml_path.read_bytes())
        full_body = clean_text("\n\n".join(sections))
        if not full_body or len(full_body) < 100:
            pmc_rejected["empty or insufficient extracted text"] += 1
            continue

        dedup_key = hashlib.sha256(f"PMC_OA::{pmcid}::{full_body[:500].lower()}".encode("utf-8")).hexdigest()
        if dedup_key in seen_hashes:
            pmc_duplicates += 1
            continue
        seen_hashes[dedup_key] = pmcid

        pmc_cleaned += 1
        license_counts[f"PMC_OA ({lic})"] += 1

        title = clean_text(entry.get("title") or meta.get("title") or pmcid)
        citation = clean_text(meta.get("citation") or "PubMed Central Open Access")
        header = f"Article: {title} ({pmcid})\n\n"
        chunk_texts = chunk_text_with_overlap(full_body, header_prefix=header)

        for idx, c_text in enumerate(chunk_texts):
            all_chunks.append(
                PreparedChunk(
                    title=title,
                    source_name=f"PMC Open Access ({citation.split(';')[0][:80]})",
                    source_url=entry.get("source_url", ""),
                    license=lic,
                    chunk_index=idx,
                    content=c_text,
                    token_count=estimate_tokens(c_text),
                    metadata={
                        "dataset_name": "PMC_OA",
                        "pmcid": pmcid,
                        "publication_date": entry.get("publication_date", ""),
                        "doi": meta.get("doi", ""),
                    },
                )
            )

    tokens = [c.token_count for c in all_chunks]
    sorted_tokens = sorted(tokens)
    total_tokens = sum(tokens)
    p95_idx = min(len(sorted_tokens) - 1, int(0.95 * len(sorted_tokens))) if sorted_tokens else 0

    medquad_samples = [c for c in all_chunks if c.metadata.get("dataset_name") == "MedQuAD"][:2]
    pmc_samples = [c for c in all_chunks if c.metadata.get("dataset_name") == "PMC_OA"][:2]

    report: Dict[str, Any] = {
        "medquad": {
            "records_inspected": medquad_inspected,
            "rejected": dict(medquad_rejected),
            "cleaned_records": medquad_cleaned,
            "duplicates_skipped": medquad_duplicates,
            "chunks_generated": sum(1 for c in all_chunks if c.metadata.get("dataset_name") == "MedQuAD"),
        },
        "pmc_oa": {
            "articles_inspected": pmc_inspected,
            "rejected": dict(pmc_rejected),
            "cleaned_records": pmc_cleaned,
            "duplicates_skipped": pmc_duplicates,
            "chunks_generated": sum(1 for c in all_chunks if c.metadata.get("dataset_name") == "PMC_OA"),
        },
        "totals": {
            "cleaned_records": medquad_cleaned + pmc_cleaned,
            "total_chunks": len(all_chunks),
            "total_estimated_tokens": total_tokens,
        },
        "token_distribution": {
            "min": sorted_tokens[0] if sorted_tokens else 0,
            "median": int(statistics.median(sorted_tokens)) if sorted_tokens else 0,
            "mean": round(statistics.mean(sorted_tokens), 1) if sorted_tokens else 0,
            "p95": sorted_tokens[p95_idx] if sorted_tokens else 0,
            "max": sorted_tokens[-1] if sorted_tokens else 0,
        },
        "license_verification": dict(license_counts),
        "embedding_config": {
            "model": EMBEDDING_MODEL,
            "dimensionality": EMBEDDING_DIMENSIONS,
            "estimated_api_batches_at_100_per_call": (len(all_chunks) + 99) // 100,
            "estimated_tokens_to_embed": total_tokens,
        },
        "sample_chunks": [
            {
                "title": c.title,
                "source_name": c.source_name,
                "source_url": c.source_url,
                "license": c.license,
                "chunk_index": c.chunk_index,
                "token_count": c.token_count,
                "metadata": c.metadata,
                "content_preview": c.content[:320],
            }
            for c in (medquad_samples + pmc_samples)
        ],
    }
    if return_chunks:
        report["chunks"] = all_chunks
    return report


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[3]
    medquad_zip = Path(
        r"C:\Users\HP\.gemini\antigravity\brain\4e1419fa-a881-45c9-ac46-e945d6669e05\.user_uploaded\media_1797348848453_5c09a0a2.zip"
    )
    pmc_path = root / "datasets" / "PMC_OA"
    report = run_preparation_dry_run(medquad_zip, pmc_path)
    print(json.dumps(report, indent=2, ensure_ascii=False))
