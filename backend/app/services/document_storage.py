"""
Stage 4G: Private Document Storage Service.

Stores uploaded medical reports in a private Supabase Storage bucket
(`public=False`) scoped by `{user_id}/{document_id}/{filename}`.
Never generates public URLs and never exposes `service_role` to clients.
"""

from __future__ import annotations

import logging
import re

from app.core.config import get_settings
from app.core.supabase_client import get_supabase_client

logger = logging.getLogger(__name__)


def _sanitize_filename(filename: str) -> str:
    base = (filename or "report").split("/")[-1].split("\\")[-1]
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return cleaned[:100] or "report"


def _ensure_private_bucket(client, bucket_name: str) -> None:
    try:
        existing = [b.name for b in client.storage.list_buckets()]
        if bucket_name not in existing:
            client.storage.create_bucket(bucket_name, options={"public": False})
    except Exception as exc:
        logger.warning("Bucket check/create note: %s", type(exc).__name__)


def upload_private_document(
    user_id: str,
    document_id: str,
    filename: str,
    file_type: str,
    data: bytes,
) -> str:
    """Upload bytes to private Supabase Storage bucket and return storage_path."""
    settings = get_settings()
    client = get_supabase_client()
    if client is None:
        raise RuntimeError("Supabase storage client is not configured.")

    bucket = settings.private_upload_bucket
    _ensure_private_bucket(client, bucket)

    safe_name = _sanitize_filename(filename)
    storage_path = f"{user_id}/{document_id}/{safe_name}"

    client.storage.from_(bucket).upload(
        path=storage_path,
        file=data,
        file_options={"content-type": file_type, "upsert": "false"},
    )
    return storage_path


def delete_private_document(storage_path: str) -> None:
    """Safely delete a private document from Supabase Storage."""
    if not storage_path:
        return
    settings = get_settings()
    client = get_supabase_client()
    if client is None:
        return
    try:
        client.storage.from_(settings.private_upload_bucket).remove([storage_path])
    except Exception as exc:
        logger.warning("Failed to remove private storage object: %s", type(exc).__name__)


def download_private_document(storage_path: str) -> bytes | None:
    """Download private document bytes in-memory for authorized backend processing."""
    if not storage_path:
        return None
    settings = get_settings()
    client = get_supabase_client()
    if client is None:
        return None
    try:
        data = client.storage.from_(settings.private_upload_bucket).download(storage_path)
        return bytes(data) if data else None
    except Exception as exc:
        logger.warning("Failed to download private storage object: %s", type(exc).__name__)
        return None
