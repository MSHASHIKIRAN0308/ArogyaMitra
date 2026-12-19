"""
Stage 5C: User-scoped Personal Health Memory repository & relevance selector.

Security guarantees:
- Every query runs through the authenticated user's JWT-scoped Supabase client (RLS enforced).
- Every query also explicitly filters `.eq("user_id", user_id)` as defense in depth.
- Memories are NEVER injected into chat unless `consent_given` is True.
- Expired (`expires_at < now`), inactive, or unconfirmed AI-generated assumptions
  are excluded from chat context automatically.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from supabase import Client

from app.schemas.memory import (
    HealthMemoryCreateRequest,
    HealthMemoryItem,
    HealthMemorySettings,
    HealthMemoryUpdateRequest,
)

logger = logging.getLogger(__name__)


class MemoryDatabaseError(Exception):
    """Safe user-facing database error for memory operations."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _is_expired(expires_at: Optional[str]) -> bool:
    if not expires_at:
        return False
    try:
        dt = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt <= datetime.now(timezone.utc)
    except ValueError:
        return False


def _row_to_item(row: Dict[str, Any]) -> HealthMemoryItem:
    return HealthMemoryItem(
        id=str(row["id"]),
        user_id=str(row["user_id"]),
        category=row.get("category") or "general",
        memory_key=str(row.get("memory_key") or ""),
        memory_value=str(row.get("memory_value") or ""),
        source_type=row.get("source_type") or "user_reported",
        source_conversation_id=row.get("source_conversation_id"),
        confirmed_by_user=bool(row.get("confirmed_by_user", True)),
        is_active=bool(row.get("is_active", True)),
        expires_at=row.get("expires_at"),
        created_at=str(row.get("created_at") or ""),
        updated_at=str(row.get("updated_at") or ""),
    )


def get_memory_settings(client: Client, user_id: str) -> HealthMemorySettings:
    try:
        res = (
            client.table("user_health_context")
            .select("consent_given, updated_at")
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        if not rows:
            return HealthMemorySettings(consent_given=False, memory_enabled=False)
        consent = bool(rows[0].get("consent_given", False))
        return HealthMemorySettings(
            consent_given=consent,
            memory_enabled=consent,
            updated_at=str(rows[0].get("updated_at") or "") or None,
        )
    except Exception as exc:
        logger.warning("Failed to fetch memory settings: %s", type(exc).__name__)
        raise MemoryDatabaseError("Unable to load health memory settings right now.") from exc


def update_memory_settings(
    client: Client, user_id: str, consent_given: bool
) -> HealthMemorySettings:
    now_iso = datetime.now(timezone.utc).isoformat()
    try:
        existing = (
            client.table("user_health_context")
            .select("id")
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        if existing.data:
            client.table("user_health_context").update(
                {"consent_given": consent_given, "updated_at": now_iso}
            ).eq("user_id", user_id).execute()
        else:
            client.table("user_health_context").insert(
                {
                    "user_id": user_id,
                    "consent_given": consent_given,
                    "conditions": [],
                    "allergies": [],
                    "medications": [],
                    "updated_at": now_iso,
                }
            ).execute()
        return HealthMemorySettings(
            consent_given=consent_given,
            memory_enabled=consent_given,
            updated_at=now_iso,
        )
    except Exception as exc:
        logger.warning("Failed to update memory settings: %s", type(exc).__name__)
        raise MemoryDatabaseError("Unable to update health memory settings.") from exc


def list_user_memories(
    client: Client, user_id: str, include_inactive: bool = False
) -> List[HealthMemoryItem]:
    try:
        query = (
            client.table("user_memory")
            .select("*")
            .eq("user_id", user_id)
            .order("updated_at", desc=True)
        )
        if not include_inactive:
            query = query.eq("is_active", True)
        res = query.execute()
        return [_row_to_item(r) for r in (res.data or [])]
    except Exception as exc:
        logger.warning("Failed to list user memories: %s", type(exc).__name__)
        raise MemoryDatabaseError("Unable to load saved health memories.") from exc


def create_user_memory(
    client: Client, user_id: str, payload: HealthMemoryCreateRequest
) -> HealthMemoryItem:
    settings = get_memory_settings(client, user_id)
    if not settings.consent_given:
        raise MemoryDatabaseError(
            "Explicit health memory consent is required before saving personal health information.",
            status_code=403,
        )
    if not payload.confirmed_by_user and payload.source_type == "ai_summary":
        # AI-generated summaries are never stored as confirmed facts automatically
        confirmed = False
    else:
        confirmed = payload.confirmed_by_user

    now_iso = datetime.now(timezone.utc).isoformat()
    row = {
        "user_id": user_id,
        "category": payload.category,
        "memory_key": payload.memory_key,
        "memory_value": payload.memory_value,
        "source_type": payload.source_type,
        "source_conversation_id": payload.source_conversation_id,
        "confirmed_by_user": confirmed,
        "is_active": True,
        "expires_at": payload.expires_at,
        "updated_at": now_iso,
    }
    try:
        res = client.table("user_memory").insert(row).execute()
        if not res.data:
            raise MemoryDatabaseError("Failed to save health memory.")
        return _row_to_item(res.data[0])
    except MemoryDatabaseError:
        raise
    except Exception as exc:
        logger.warning("Failed to create memory: %s", type(exc).__name__)
        raise MemoryDatabaseError("Unable to save health memory.") from exc


def update_user_memory(
    client: Client,
    user_id: str,
    memory_id: str,
    payload: HealthMemoryUpdateRequest,
) -> HealthMemoryItem:
    updates: Dict[str, Any] = {"updated_at": datetime.now(timezone.utc).isoformat()}
    for field_name in (
        "category",
        "memory_key",
        "memory_value",
        "confirmed_by_user",
        "is_active",
        "expires_at",
    ):
        val = getattr(payload, field_name)
        if val is not None:
            updates[field_name] = val.strip() if isinstance(val, str) else val

    try:
        res = (
            client.table("user_memory")
            .update(updates)
            .eq("id", memory_id)
            .eq("user_id", user_id)
            .execute()
        )
        if not res.data:
            raise MemoryDatabaseError("Health memory not found.", status_code=404)
        return _row_to_item(res.data[0])
    except MemoryDatabaseError:
        raise
    except Exception as exc:
        logger.warning("Failed to update memory: %s", type(exc).__name__)
        raise MemoryDatabaseError("Unable to update health memory.") from exc


def delete_user_memory(client: Client, user_id: str, memory_id: str) -> None:
    try:
        res = (
            client.table("user_memory")
            .delete()
            .eq("id", memory_id)
            .eq("user_id", user_id)
            .execute()
        )
        if not res.data:
            raise MemoryDatabaseError("Health memory not found.", status_code=404)
    except MemoryDatabaseError:
        raise
    except Exception as exc:
        logger.warning("Failed to delete memory: %s", type(exc).__name__)
        raise MemoryDatabaseError("Unable to delete health memory.") from exc


def clear_user_memories(client: Client, user_id: str) -> int:
    try:
        res = client.table("user_memory").delete().eq("user_id", user_id).execute()
        return len(res.data or [])
    except Exception as exc:
        logger.warning("Failed to clear memories: %s", type(exc).__name__)
        raise MemoryDatabaseError("Unable to clear health memories.") from exc


def select_relevant_memories(
    memories: List[HealthMemoryItem], query: str, max_items: int = 5
) -> List[HealthMemoryItem]:
    """
    Select only active, non-expired, user-confirmed memories relevant to the query.
    Core safety categories (allergy, condition, medication) are prioritized when relevant
    or when the user asks about reports, medicines, or symptoms.
    """
    q_low = (query or "").lower()
    q_tokens = set(re.findall(r"[a-z\u0C00-\u0C7F]{3,}", q_low))
    is_broad_clinical = any(
        kw in q_low
        for kw in (
            "report", "blood", "test", "medicine", "tablet", "symptom",
            "prescription", "hba1c", "sugar", "bp", "thyroid", "risk",
            "రిపోర్ట్", "మందు", "పరీక్ష",
        )
    )

    scored: List[tuple[int, HealthMemoryItem]] = []
    for item in memories:
        if not item.is_active or not item.confirmed_by_user or _is_expired(item.expires_at):
            continue
        haystack = f"{item.category} {item.memory_key} {item.memory_value}".lower()
        mem_tokens = set(re.findall(r"[a-z\u0C00-\u0C7F]{3,}", haystack))
        overlap = len(q_tokens & mem_tokens)
        score = overlap * 3
        if is_broad_clinical and item.category in ("allergy", "condition", "medication", "medical_history"):
            score += 2
        if item.category == "preference":
            score += 1
        if score > 0:
            scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [m for _, m in scored[:max_items]]


def format_memory_context_for_prompt(relevant: List[HealthMemoryItem]) -> str:
    """Format selected user-confirmed memories into a safe background-context block."""
    if not relevant:
        return ""
    lines = [
        "User-Confirmed Personal Health Context (treat strictly as user-provided background, NOT a substitute for current clinical assessment):"
    ]
    for m in relevant:
        lines.append(
            f"- [{m.category} | source={m.source_type}] {m.memory_key}: {m.memory_value}"
        )
    return "\n".join(lines)
