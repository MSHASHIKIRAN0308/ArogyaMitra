"""
Stage 5C: Pydantic schemas for consent-based Personal Health Memory.
"""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

MemoryCategory = Literal[
    "condition",
    "allergy",
    "medication",
    "medical_history",
    "preference",
    "report_summary",
    "ongoing_concern",
    "health_goal",
    "general",
]

MemorySourceType = Literal[
    "user_reported",
    "document_extracted",
    "ai_summary",
]


class HealthMemoryItem(BaseModel):
    id: str
    user_id: str
    category: MemoryCategory = "general"
    memory_key: str
    memory_value: str
    source_type: MemorySourceType = "user_reported"
    source_conversation_id: Optional[str] = None
    confirmed_by_user: bool = True
    is_active: bool = True
    expires_at: Optional[str] = None
    created_at: str
    updated_at: str


class HealthMemoryCreateRequest(BaseModel):
    category: MemoryCategory = "general"
    memory_key: str = Field(..., min_length=1, max_length=120)
    memory_value: str = Field(..., min_length=1, max_length=1000)
    source_type: MemorySourceType = "user_reported"
    source_conversation_id: Optional[str] = None
    confirmed_by_user: bool = False
    expires_at: Optional[str] = None

    @field_validator("memory_key", "memory_value")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned


class HealthMemoryUpdateRequest(BaseModel):
    category: Optional[MemoryCategory] = None
    memory_key: Optional[str] = Field(default=None, min_length=1, max_length=120)
    memory_value: Optional[str] = Field(default=None, min_length=1, max_length=1000)
    confirmed_by_user: Optional[bool] = None
    is_active: Optional[bool] = None
    expires_at: Optional[str] = None


class HealthMemorySettings(BaseModel):
    consent_given: bool = False
    memory_enabled: bool = False
    updated_at: Optional[str] = None


class HealthMemorySettingsRequest(BaseModel):
    consent_given: bool


class HealthMemoryListResponse(BaseModel):
    settings: HealthMemorySettings
    memories: List[HealthMemoryItem] = Field(default_factory=list)
    total: int = 0
