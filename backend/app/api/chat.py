import logging
from typing import List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import (
    AuthenticatedUser,
    get_optional_authenticated_user,
    get_user_supabase_client,
)
from app.core.config import get_settings
from app.rag.retriever import RagRetrievalError, retrieve_medical_knowledge
from app.schemas.chat import ChatRequest, ChatResponse, RagSource
from app.services.chat_repository import (
    ChatDatabaseError,
    ensure_profile_exists,
    get_or_create_conversation,
    load_conversation_history,
    load_conversation_messages_with_sources,
    save_message,
)
from app.services.gemini_service import GeminiServiceError, generate_chat_reply
from app.services.language_detector import detect_message_language
from app.services.medical_intent import classify_medical_intent
from app.services.medical_safety import (
    evaluate_medical_safety,
    format_safety_evaluation_for_prompt,
)
from app.services.memory_repository import (
    format_memory_context_for_prompt,
    get_memory_settings,
    list_user_memories,
    select_relevant_memories,
)
from app.services.symptom_analyzer import (
    analyze_conversation_symptom_context,
    format_symptom_context_for_prompt,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Chat"])


def _safe_retrieve(query: str, access_token: Optional[str]) -> tuple[list, List[RagSource]]:
    """Retrieve RAG chunks and convert citations, falling back safely on errors."""
    try:
        chunks, citations = retrieve_medical_knowledge(
            query=query,
            user_access_token=access_token,
        )
        sources = [
            RagSource(
                title=c.title,
                source_name=c.source_name,
                source_url=c.source_url,
                license=c.license,
                similarity=c.similarity,
            )
            for c in citations
        ]
        return chunks, sources
    except RagRetrievalError:
        logger.warning("RAG retrieval failed; proceeding without retrieved context.")
        return [], []


@router.post("/chat", response_model=ChatResponse, summary="Send a message to ArogyaMitra AI")
def chat(
    payload: ChatRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_authenticated_user),
) -> ChatResponse:
    """
    Process a user message with RAG retrieval + Google Gemini.
    - When authenticated via Supabase Bearer JWT, enforces RLS and persists
      the conversation, messages, and RAG source citations in Supabase PostgreSQL.
    - When unauthenticated, runs statelessly without accessing user database records.
    """
    settings = get_settings()
    detected = detect_message_language(payload.message)

    if user is None:
        history = list(payload.history or [])[-settings.max_history_messages :]
        intent = classify_medical_intent(payload.message, has_history=bool(history))
        safety_note = format_safety_evaluation_for_prompt(evaluate_medical_safety(payload.message))
        sym_note = format_symptom_context_for_prompt(
            analyze_conversation_symptom_context(payload.message, history)
        )
        combined_note = "\n\n".join(n for n in (safety_note, sym_note) if n)
        chunks, sources = _safe_retrieve(payload.message, access_token=None)
        try:
            reply_text, model_name = generate_chat_reply(
                message=payload.message,
                history=history,
                language=detected.language,
                retrieved_chunks=chunks,
                intent=intent,
                symptom_context_note=combined_note,
            )
        except GeminiServiceError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

        return ChatResponse(
            conversation_id=payload.conversation_id or str(uuid4()),
            response=reply_text,
            status="success",
            persisted=False,
            model=model_name,
            sources=sources,
        )

    # Authenticated flow: enforce Supabase RLS via user's JWT
    client = get_user_supabase_client(user.access_token)
    try:
        ensure_profile_exists(client, user.user_id, detected.db_language)
        conv_id = get_or_create_conversation(
            client=client,
            user_id=user.user_id,
            conversation_id=payload.conversation_id,
            title_seed=payload.message,
            language=detected.db_language,
        )
        history = load_conversation_history(
            client=client,
            conversation_id=conv_id,
            user_id=user.user_id,
            limit=settings.max_history_messages,
        )
    except ChatDatabaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    intent = classify_medical_intent(payload.message, has_history=bool(history))
    safety_note = format_safety_evaluation_for_prompt(evaluate_medical_safety(payload.message))
    sym_note = format_symptom_context_for_prompt(
        analyze_conversation_symptom_context(payload.message, history)
    )
    combined_note = "\n\n".join(n for n in (safety_note, sym_note) if n)

    # Stage 5C: Retrieve user-confirmed personal health memory ONLY when consent is enabled
    memory_note = ""
    try:
        mem_settings = get_memory_settings(client, user.user_id)
        if mem_settings.consent_given:
            all_memories = list_user_memories(client, user.user_id)
            relevant_memories = select_relevant_memories(all_memories, payload.message)
            memory_note = format_memory_context_for_prompt(relevant_memories)
    except Exception:
        memory_note = ""

    chunks, sources = _safe_retrieve(payload.message, access_token=user.access_token)

    try:
        reply_text, model_name = generate_chat_reply(
            message=payload.message,
            history=history,
            language=detected.language,
            retrieved_chunks=chunks,
            intent=intent,
            symptom_context_note=combined_note,
            memory_context_note=memory_note,
        )
    except GeminiServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    try:
        save_message(
            client=client,
            conversation_id=conv_id,
            user_id=user.user_id,
            role="user",
            content=payload.message,
        )
        save_message(
            client=client,
            conversation_id=conv_id,
            user_id=user.user_id,
            role="assistant",
            content=reply_text,
            sources=[s.model_dump() for s in sources],
        )
    except ChatDatabaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    return ChatResponse(
        conversation_id=conv_id,
        response=reply_text,
        status="success",
        persisted=True,
        model=model_name,
        sources=sources,
    )


@router.get("/conversations", summary="List authenticated user's conversations")
def list_conversations(
    user: Optional[AuthenticatedUser] = Depends(get_optional_authenticated_user),
) -> dict:
    """Return conversations belonging to the authenticated user."""
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access saved conversations.",
        )

    client = get_user_supabase_client(user.access_token)
    try:
        res = (
            client.table("conversations")
            .select("id, title, language, created_at, updated_at")
            .eq("user_id", user.user_id)
            .order("updated_at", desc=True)
            .limit(30)
            .execute()
        )
        return {"conversations": res.data or []}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to load conversations.",
        ) from exc


@router.get(
    "/conversations/{conversation_id}/messages",
    summary="List messages for an authenticated user's conversation",
)
def list_conversation_messages(
    conversation_id: str,
    user: Optional[AuthenticatedUser] = Depends(get_optional_authenticated_user),
) -> dict:
    """Return messages (and sources) for a conversation owned by the authenticated user."""
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access saved messages.",
        )

    client = get_user_supabase_client(user.access_token)
    try:
        valid_id = get_or_create_conversation(
            client=client,
            user_id=user.user_id,
            conversation_id=conversation_id,
            title_seed="",
            language="en",
        )
        messages = load_conversation_messages_with_sources(
            client=client,
            conversation_id=valid_id,
            user_id=user.user_id,
            limit=50,
        )
        return {
            "conversation_id": valid_id,
            "messages": messages,
        }
    except HTTPException:
        raise
    except ChatDatabaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
