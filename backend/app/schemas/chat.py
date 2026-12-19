from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class RagSource(BaseModel):
    """Verified medical source citation returned by RAG retrieval."""

    title: str
    source_name: str
    source_url: str = ""
    license: str
    similarity: float


class ChatHistoryItem(BaseModel):
    """Single historical turn passed for stateless follow-up context."""

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    """Request payload for POST /chat."""

    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: Optional[str] = Field(default=None, max_length=128)
    language: Literal["en", "te", "te_en", "auto"] = "auto"
    history: Optional[List[ChatHistoryItem]] = Field(default=None, max_length=20)

    @field_validator("message")
    @classmethod
    def validate_non_empty_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty or whitespace only.")
        return cleaned


class ChatResponse(BaseModel):
    """Response payload for POST /chat."""

    conversation_id: str
    response: str
    status: Literal["success"] = "success"
    persisted: bool = False
    model: str
    sources: List[RagSource] = Field(default_factory=list)
