"""
Stage 5C: Authenticated Personal Health Memory REST APIs.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import (
    AuthenticatedUser,
    get_user_supabase_client,
    require_authenticated_user,
)
from app.schemas.memory import (
    HealthMemoryCreateRequest,
    HealthMemoryItem,
    HealthMemoryListResponse,
    HealthMemorySettings,
    HealthMemorySettingsRequest,
    HealthMemoryUpdateRequest,
)
from app.services.memory_repository import (
    MemoryDatabaseError,
    clear_user_memories,
    create_user_memory,
    delete_user_memory,
    get_memory_settings,
    list_user_memories,
    update_memory_settings,
    update_user_memory,
)

router = APIRouter(prefix="/memory", tags=["Health Memory"])


@router.get("/settings", response_model=HealthMemorySettings)
def read_settings(
    user: AuthenticatedUser = Depends(require_authenticated_user),
) -> HealthMemorySettings:
    client = get_user_supabase_client(user.access_token)
    try:
        return get_memory_settings(client, user.user_id)
    except MemoryDatabaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.put("/settings", response_model=HealthMemorySettings)
def save_settings(
    payload: HealthMemorySettingsRequest,
    user: AuthenticatedUser = Depends(require_authenticated_user),
) -> HealthMemorySettings:
    client = get_user_supabase_client(user.access_token)
    try:
        return update_memory_settings(client, user.user_id, payload.consent_given)
    except MemoryDatabaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("", response_model=HealthMemoryListResponse)
def list_memories(
    user: AuthenticatedUser = Depends(require_authenticated_user),
) -> HealthMemoryListResponse:
    client = get_user_supabase_client(user.access_token)
    try:
        settings = get_memory_settings(client, user.user_id)
        items = list_user_memories(client, user.user_id)
        return HealthMemoryListResponse(
            settings=settings,
            memories=items,
            total=len(items),
        )
    except MemoryDatabaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("", response_model=HealthMemoryItem, status_code=201)
def add_memory(
    payload: HealthMemoryCreateRequest,
    user: AuthenticatedUser = Depends(require_authenticated_user),
) -> HealthMemoryItem:
    client = get_user_supabase_client(user.access_token)
    try:
        return create_user_memory(client, user.user_id, payload)
    except MemoryDatabaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.patch("/{memory_id}", response_model=HealthMemoryItem)
def edit_memory(
    memory_id: str,
    payload: HealthMemoryUpdateRequest,
    user: AuthenticatedUser = Depends(require_authenticated_user),
) -> HealthMemoryItem:
    client = get_user_supabase_client(user.access_token)
    try:
        return update_user_memory(client, user.user_id, memory_id, payload)
    except MemoryDatabaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.delete("/{memory_id}")
def remove_memory(
    memory_id: str,
    user: AuthenticatedUser = Depends(require_authenticated_user),
) -> dict:
    client = get_user_supabase_client(user.access_token)
    try:
        delete_user_memory(client, user.user_id, memory_id)
        return {"status": "deleted", "id": memory_id}
    except MemoryDatabaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.delete("")
def clear_memories(
    user: AuthenticatedUser = Depends(require_authenticated_user),
) -> dict:
    client = get_user_supabase_client(user.access_token)
    try:
        removed = clear_user_memories(client, user.user_id)
        return {"status": "cleared", "deleted_count": removed}
    except MemoryDatabaseError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
