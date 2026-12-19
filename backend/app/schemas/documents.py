from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

from app.schemas.chat import ChatHistoryItem, RagSource


class ExtractedPage(BaseModel):
    """Page-level extracted text and method provenance."""

    page_number: int
    extraction_method: Literal["pdf_text", "ocr", "unavailable"]
    text: str = ""
    ocr_confidence: Optional[float] = None
    warning: Optional[str] = None


class LabTestResult(BaseModel):
    """Single extracted test result with strict nullability for missing fields."""

    test_name: str
    observed_value: Optional[str] = None
    unit: Optional[str] = None
    reference_range: Optional[str] = None
    abnormal_flag: Optional[str] = None
    page_number: Optional[int] = None


class StructuredReportData(BaseModel):
    """Structured medical report extraction grounded in OCR/PDF text."""

    patient_name: Optional[str] = None
    report_date: Optional[str] = None
    facility_name: Optional[str] = None
    test_results: List[LabTestResult] = Field(default_factory=list)
    observations: List[str] = Field(default_factory=list)
    ocr_disclaimer: str = (
        "Automated PDF/OCR extraction may contain errors. Please verify all "
        "values against your original medical report and consult a qualified "
        "healthcare professional for clinical interpretation."
    )


class DocumentRecord(BaseModel):
    """API representation of an uploaded medical document."""

    document_id: str
    user_id: str
    file_name: str
    file_type: str
    storage_path: str
    processing_status: Literal[
        "completed",
        "extracted_text_only",
        "ocr_unavailable",
        "failed",
    ]
    page_count: int = 0
    pages: List[ExtractedPage] = Field(default_factory=list)
    structured_data: StructuredReportData = Field(
        default_factory=StructuredReportData
    )
    created_at: str
    processed_at: Optional[str] = None


class DocumentStatusResponse(BaseModel):
    """Lightweight status response for GET /documents/{document_id}/status."""

    document_id: str
    file_name: str
    processing_status: str
    page_count: int
    processed_at: Optional[str] = None


class DocumentListResponse(BaseModel):
    """List response for GET /documents."""

    documents: List[DocumentRecord] = Field(default_factory=list)


class DocumentAskRequest(BaseModel):
    """Request payload for POST /documents/{document_id}/ask."""

    question: str = Field(..., min_length=1, max_length=2000)
    language: Literal["en", "te", "te_en", "auto"] = "auto"
    history: List[ChatHistoryItem] = Field(default_factory=list)

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty.")
        return cleaned


class DocumentAskResponse(BaseModel):
    """Response payload for POST /documents/{document_id}/ask."""

    document_id: str
    answer: str
    model: str
    sources: List[RagSource] = Field(default_factory=list)
    report_pages_referenced: List[int] = Field(default_factory=list)


class DocumentClassifyResponse(BaseModel):
    """Centralized classification result for POST /documents/{document_id}/classify."""

    document_id: str
    document_type: Literal[
        "laboratory_report",
        "medical_prescription",
        "radiology_report",
        "medical_imaging",
        "discharge_summary",
        "medical_certificate",
        "other_medical_document",
        "unknown_document",
    ]
    classification_confidence: Literal["high", "medium", "low"]
    recommended_workflow: Literal[
        "lab_report",
        "prescription",
        "radiology",
        "medical_imaging",
        "discharge_summary",
        "medical_certificate",
        "general_medical",
        "needs_clarification",
    ]
    reason: str
    scores: dict[str, int] = Field(default_factory=dict)


class SmartAnalyzeRequest(BaseModel):
    """Request payload for POST /documents/{document_id}/smart-analyze."""

    language: Literal["en", "te"] = "en"
    force_refresh: bool = False
    override_document_type: Optional[Literal["laboratory_report", "medical_prescription"]] = None


class SmartAnalyzeResponse(BaseModel):
    """Unified backend-routed analysis result for any uploaded medical document."""

    document_id: str
    document_type: str
    classification_confidence: Literal["high", "medium", "low"]
    workflow: str
    message: str
    analysis: Optional[dict] = None
    prescription: Optional[dict] = None
