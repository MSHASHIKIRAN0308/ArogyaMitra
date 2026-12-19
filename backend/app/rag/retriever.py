"""
Stage 4F: Medical Knowledge Vector Retriever.

Embeds user queries using the shared `models/gemini-embedding-001` (1536-dim,
RETRIEVAL_QUERY) configuration and queries Supabase `match_medical_knowledge` RPC.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from app.core.auth import get_user_supabase_client
from app.core.config import get_settings
from app.core.supabase_client import get_supabase_client
from app.rag.embeddings import generate_embeddings

logger = logging.getLogger(__name__)


class RagRetrievalError(Exception):
    """Safe error raised when RAG embedding or vector search fails."""


@dataclass(frozen=True)
class RetrievedChunk:
    """Single retrieved medical knowledge chunk."""

    id: str
    title: str
    source_name: str
    source_url: str
    license: str
    chunk_index: int
    content: str
    similarity: float


@dataclass(frozen=True)
class SourceCitation:
    """Deduplicated citation metadata returned to API clients."""

    title: str
    source_name: str
    source_url: str
    license: str
    similarity: float


_STOPWORDS = {
    "what", "when", "where", "which", "who", "how", "why", "have", "has", "had",
    "with", "from", "that", "this", "these", "those", "about", "been", "since",
    "very", "much", "some", "more", "feel", "feeling", "having", "explain",
    "please", "help", "tell", "know", "mean", "does", "should", "could", "would",
    "need", "take", "like", "just", "also", "into", "your", "mine", "been",
}


def _is_chunk_topically_relevant(query: str, title: str, content: str, similarity: float) -> bool:
    """
    Prevent unrelated pilot-corpus chunks from hijacking specific symptom/topic queries.
    - Non-ASCII queries (e.g., Telugu script) bypass English lexical check.
    - High-similarity semantic matches (>= 0.72) are kept directly.
    - Moderate-similarity matches require at least one meaningful topic term overlap.
    """
    if similarity >= 0.72:
        return True
    if re.search(r"[\u0C00-\u0C7F]", query):
        return similarity >= 0.60
    q_tokens = {
        tok for tok in re.findall(r"[a-z]{4,}", query.lower()) if tok not in _STOPWORDS
    }
    if not q_tokens:
        return True
    haystack = f"{title} {content}".lower()
    return any(tok in haystack for tok in q_tokens)


def retrieve_medical_knowledge(
    query: str,
    user_access_token: Optional[str] = None,
    match_count: Optional[int] = None,
    match_threshold: Optional[float] = None,
) -> Tuple[List[RetrievedChunk], List[SourceCitation]]:
    """
    Retrieve relevant medical knowledge chunks for a user query.

    - Uses `RETRIEVAL_QUERY` task type with `models/gemini-embedding-001` (1536-dim).
    - Uses user's JWT-scoped Supabase client when authenticated (RLS-enforced),
      or backend-only `service_role` for public `medical_knowledge` when unauthenticated.
    """
    cleaned_query = (query or "").strip()
    if not cleaned_query:
        return [], []

    settings = get_settings()
    top_k = match_count if match_count is not None else settings.rag_match_count
    threshold = (
        match_threshold
        if match_threshold is not None
        else settings.rag_match_threshold
    )

    try:
        vectors, _ = generate_embeddings(
            [cleaned_query], task_type="RETRIEVAL_QUERY", max_retries=2
        )
        query_vec = vectors[0]
    except Exception as exc:
        logger.warning("Query embedding failed: %s", type(exc).__name__)
        raise RagRetrievalError("Failed to embed medical query.") from exc

    client = (
        get_user_supabase_client(user_access_token)
        if user_access_token
        else get_supabase_client()
    )
    if client is None:
        raise RagRetrievalError("Database client is not configured.")

    try:
        res = client.rpc(
            "match_medical_knowledge",
            {
                "query_embedding": query_vec,
                "match_count": top_k,
                "match_threshold": threshold,
            },
        ).execute()
    except Exception as exc:
        logger.warning("match_medical_knowledge RPC failed: %s", type(exc).__name__)
        raise RagRetrievalError("Failed to query medical knowledge base.") from exc

    rows = res.data or []
    chunks: List[RetrievedChunk] = []
    citations_by_key: dict[tuple[str, str], SourceCitation] = {}
    seen_content_sigs: set[str] = set()

    for row in rows:
        title = str(row.get("title") or "").strip()
        source_name = str(row.get("source_name") or "").strip()
        source_url = str(row.get("source_url") or "").strip()
        lic = str(row.get("license") or "").strip()
        content = str(row.get("content") or "").strip()
        similarity = float(row.get("similarity") or 0.0)

        if not content or similarity < threshold:
            continue
        if not _is_chunk_topically_relevant(cleaned_query, title, content, similarity):
            continue
        content_sig = re.sub(r"\s+", " ", content.lower())[:160]
        if content_sig in seen_content_sigs:
            continue
        seen_content_sigs.add(content_sig)

        chunks.append(
            RetrievedChunk(
                id=str(row.get("id") or ""),
                title=title,
                source_name=source_name,
                source_url=source_url,
                license=lic,
                chunk_index=int(row.get("chunk_index") or 0),
                content=content,
                similarity=round(similarity, 4),
            )
        )

        key = (title, source_url)
        existing = citations_by_key.get(key)
        if existing is None or similarity > existing.similarity:
            citations_by_key[key] = SourceCitation(
                title=title,
                source_name=source_name,
                source_url=source_url,
                license=lic,
                similarity=round(similarity, 4),
            )

    citations = sorted(
        citations_by_key.values(), key=lambda c: c.similarity, reverse=True
    )
    return chunks, citations
