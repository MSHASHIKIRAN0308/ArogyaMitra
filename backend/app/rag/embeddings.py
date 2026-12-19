"""
Shared Embedding Configuration for ArogyaMitra RAG (Stage 4D+).

Ensures document ingestion embeddings and query retrieval embeddings use
the exact same Gemini embedding model and 1536-dimensional configuration
matching Supabase `medical_knowledge.embedding VECTOR(1536)`.
"""

import logging
import time
from typing import List, Literal, Tuple

from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from app.core.config import get_settings

logger = logging.getLogger(__name__)

EMBEDDING_MODEL = "models/gemini-embedding-001"
EMBEDDING_DIMENSIONS = 1536


def generate_embeddings(
    texts: List[str],
    task_type: Literal["RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"] = "RETRIEVAL_DOCUMENT",
    max_retries: int = 3,
) -> Tuple[List[List[float]], int]:
    """
    Generate 1536-dimensional embeddings using Google's `gemini-embedding-001`
    with exponential backoff retry on rate-limit (429) or transient errors.

    Returns:
        Tuple of (embeddings_list, retries_used).
    """
    if not texts:
        return [], 0

    settings = get_settings()
    if not settings.is_gemini_configured:
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    client = genai.Client(api_key=settings.clean_gemini_api_key)
    retries_used = 0
    delay = 15.0

    for attempt in range(max_retries + 1):
        try:
            response = client.models.embed_content(
                model=EMBEDDING_MODEL,
                contents=texts,
                config=genai_types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=EMBEDDING_DIMENSIONS,
                ),
            )
            vectors = [list(emb.values) for emb in response.embeddings]
            for vec in vectors:
                if len(vec) != EMBEDDING_DIMENSIONS:
                    raise ValueError(
                        f"Expected {EMBEDDING_DIMENSIONS}-dim embedding, got {len(vec)}"
                    )
            return vectors, retries_used
        except genai_errors.APIError as exc:
            code = getattr(exc, "code", None)
            if attempt < max_retries and code in (429, 500, 502, 503, 504):
                retries_used += 1
                logger.warning("Embedding API retry %s/%s (status=%s)", attempt + 1, max_retries, code)
                time.sleep(delay)
                delay *= 2
                continue
            raise
        except Exception:
            if attempt < max_retries:
                retries_used += 1
                time.sleep(delay)
                delay *= 2
                continue
            raise

    raise RuntimeError("Exceeded maximum embedding retries.")
