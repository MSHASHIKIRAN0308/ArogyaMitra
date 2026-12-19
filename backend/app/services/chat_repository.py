import logging
from typing import List, Literal, Optional
from uuid import UUID

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.chat import ChatHistoryItem

logger = logging.getLogger(__name__)


class ChatDatabaseError(Exception):
    """Safe, user-facing database error."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _validate_uuid(value: str) -> str:
    try:
        return str(UUID(value))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid conversation_id format.",
        ) from exc


def ensure_profile_exists(
    client: Client, user_id: str, language: Literal["en", "te"]
) -> None:
    """Ensure a public.profiles row exists for the authenticated user."""
    try:
        client.table("profiles").upsert(
            {"id": user_id, "preferred_language": language},
            on_conflict="id",
        ).execute()
    except Exception as exc:
        logger.warning("Failed to ensure user profile: %s", type(exc).__name__)
        raise ChatDatabaseError("Unable to access user profile.") from exc


def get_or_create_conversation(
    client: Client,
    user_id: str,
    conversation_id: Optional[str],
    title_seed: str,
    language: Literal["en", "te"],
) -> str:
    """Verify ownership of an existing conversation or create a new one."""
    if conversation_id:
        valid_id = _validate_uuid(conversation_id)
        try:
            res = (
                client.table("conversations")
                .select("id")
                .eq("id", valid_id)
                .eq("user_id", user_id)
                .limit(1)
                .execute()
            )
        except Exception as exc:
            logger.warning("Failed to look up conversation: %s", type(exc).__name__)
            raise ChatDatabaseError("Unable to load conversation.") from exc

        if not res.data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
        return valid_id

    title = title_seed[:60].strip() or "New Conversation"
    try:
        res = (
            client.table("conversations")
            .insert(
                {
                    "user_id": user_id,
                    "title": title,
                    "language": language,
                }
            )
            .execute()
        )
        if not res.data:
            raise ChatDatabaseError("Failed to create conversation.")
        return str(res.data[0]["id"])
    except ChatDatabaseError:
        raise
    except Exception as exc:
        logger.warning("Failed to create conversation: %s", type(exc).__name__)
        raise ChatDatabaseError("Unable to create conversation.") from exc


def load_conversation_history(
    client: Client,
    conversation_id: str,
    user_id: str,
    limit: int = 20,
) -> List[ChatHistoryItem]:
    """Load recent messages for a conversation owned by the authenticated user."""
    try:
        res = (
            client.table("messages")
            .select("role, content")
            .eq("conversation_id", conversation_id)
            .eq("user_id", user_id)
            .order("created_at", desc=False)
            .limit(limit)
            .execute()
        )
    except Exception as exc:
        logger.warning("Failed to load conversation history: %s", type(exc).__name__)
        raise ChatDatabaseError("Unable to load conversation history.") from exc

    history: List[ChatHistoryItem] = []
    for row in res.data or []:
        role = row.get("role")
        content = row.get("content")
        if role in ("user", "assistant") and isinstance(content, str) and content.strip():
            history.append(ChatHistoryItem(role=role, content=content))
    return history


def load_conversation_messages_with_sources(
    client: Client,
    conversation_id: str,
    user_id: str,
    limit: int = 50,
) -> List[dict]:
    """Load messages including persisted source citations for UI/API retrieval."""
    try:
        res = (
            client.table("messages")
            .select("role, content, sources")
            .eq("conversation_id", conversation_id)
            .eq("user_id", user_id)
            .order("created_at", desc=False)
            .limit(limit)
            .execute()
        )
    except Exception as exc:
        logger.warning("Failed to load conversation messages: %s", type(exc).__name__)
        raise ChatDatabaseError("Unable to load conversation messages.") from exc

    items: List[dict] = []
    for row in res.data or []:
        role = row.get("role")
        content = row.get("content")
        if role in ("user", "assistant") and isinstance(content, str) and content.strip():
            items.append({
                "role": role,
                "content": content,
                "sources": row.get("sources") or [],
            })
    return items


def save_message(
    client: Client,
    conversation_id: str,
    user_id: str,
    role: Literal["user", "assistant"],
    content: str,
    sources: Optional[List[dict]] = None,
) -> None:
    """Persist a single chat message (and optional RAG sources) to Supabase."""
    try:
        payload = {
            "conversation_id": conversation_id,
            "user_id": user_id,
            "role": role,
            "content": content,
        }
        if sources is not None:
            payload["sources"] = sources
        client.table("messages").insert(payload).execute()
    except Exception as exc:
        logger.warning("Failed to save %s message: %s", role, type(exc).__name__)
        raise ChatDatabaseError("Unable to save chat message.") from exc
