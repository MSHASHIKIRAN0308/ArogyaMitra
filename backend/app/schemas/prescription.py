from enum import Enum
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class DocumentType(str, Enum):
    """Classification of an uploaded medical document."""

    PRINTED_PRESCRIPTION = "printed_prescription"
    HANDWRITTEN_PRESCRIPTION = "handwritten_prescription"
    MIXED_PRESCRIPTION = "mixed_prescription"
    MEDICAL_PRESCRIPTION = "medical_prescription"
    LABORATORY_REPORT = "laboratory_report"
    DIAGNOSTIC_REPORT = "diagnostic_report"
    DISCHARGE_SUMMARY = "discharge_summary"
    OTHER_MEDICAL_DOCUMENT = "other_medical_document"
    UNCERTAIN = "uncertain_document_type"


PRESCRIPTION_DOCUMENT_TYPES = {
    DocumentType.PRINTED_PRESCRIPTION,
    DocumentType.HANDWRITTEN_PRESCRIPTION,
    DocumentType.MIXED_PRESCRIPTION,
    DocumentType.MEDICAL_PRESCRIPTION,
}


class ConfidenceLevel(str, Enum):
    """Extraction or classification confidence level."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class PrescriptionMedicineItem(BaseModel):
    """Single medicine entry extracted strictly from prescription text/vision."""

    medicine_name_as_written: Optional[str] = None
    normalized_medicine_name: Optional[str] = None
    brand_name: Optional[str] = None
    generic_name: Optional[str] = None
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    prescribed_dose: Optional[str] = None
    route: Optional[str] = None
    frequency: Optional[str] = None
    duration: Optional[str] = None
    timing_instructions: Optional[str] = None
    quantity: Optional[str] = None
    special_instructions: Optional[str] = None
    extraction_confidence: ConfidenceLevel = ConfidenceLevel.LOW
    field_confidence: Dict[str, ConfidenceLevel] = Field(default_factory=dict)
    source_page: Optional[int] = None
    source_text: Optional[str] = None
    verification_warnings: List[str] = Field(default_factory=list)


class PrescriptionData(BaseModel):
    """Structured prescription extraction grounded in uploaded document."""

    document_id: str
    document_type: DocumentType = DocumentType.UNCERTAIN
    classification_confidence: ConfidenceLevel = ConfidenceLevel.LOW
    recognition_status: Literal[
        "recognized",
        "partially_recognized",
        "needs_verification",
        "unreadable",
        "not_a_prescription",
    ] = "needs_verification"
    requires_user_confirmation: bool = True
    prescription_date: Optional[str] = None
    prescriber_name: Optional[str] = None
    facility_name: Optional[str] = None
    patient_name: Optional[str] = None
    medicines: List[PrescriptionMedicineItem] = Field(default_factory=list)
    allergies_or_warnings: List[str] = Field(default_factory=list)
    missing_or_unclear_fields: List[str] = Field(default_factory=list)
    unreadable_or_uncertain_sections: List[str] = Field(default_factory=list)
    verification_warnings: List[str] = Field(default_factory=list)
    extraction_disclaimer: str = (
        "Automated prescription reading may contain OCR or handwriting-interpretation errors. "
        "Always verify medicine names, strengths, and instructions against your original "
        "prescription, prescribing doctor, or licensed pharmacist."
    )


class MedicineLookupRequest(BaseModel):
    """Request payload for POST /medicines/lookup."""

    medicine_name: str = Field(..., min_length=2, max_length=120)
    language: Literal["en", "te"] = "en"

    @field_validator("medicine_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Medicine name must be at least 2 characters.")
        return cleaned


class MedicineCandidateMatch(BaseModel):
    """Unverified plausible medicine candidate requiring user/pharmacist confirmation."""

    brand_name: Optional[str] = None
    generic_name: str
    active_ingredients: List[str] = Field(default_factory=list)
    strength: Optional[str] = None
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    reason: str
    source_name: str


class MedicineInformationResponse(BaseModel):
    """Verified general medicine information from official public labeling & reference catalogs."""

    query: str
    found: bool
    verification_status: Literal[
        "verified",
        "possible_match",
        "unable_to_identify",
    ] = "unable_to_identify"
    original_extracted_name: Optional[str] = None
    normalized_name: Optional[str] = None
    verified_brand_name: Optional[str] = None
    verified_generic_name: Optional[str] = None
    active_ingredients: List[str] = Field(default_factory=list)
    strength: Optional[str] = None
    dosage_form: Optional[str] = None
    brand_names: List[str] = Field(default_factory=list)
    manufacturer: Optional[str] = None
    category: Optional[str] = None
    approved_uses: Optional[str] = None
    how_it_works: Optional[str] = None
    precautions: Optional[str] = None
    common_side_effects: Optional[str] = None
    interaction_warnings: Optional[str] = None
    storage_information: Optional[str] = None
    source_name: Optional[str] = None
    source_url: Optional[str] = None
    verification_date: Optional[str] = None
    match_confidence: ConfidenceLevel = ConfidenceLevel.LOW
    candidate_matches: List[MedicineCandidateMatch] = Field(default_factory=list)
    language: Literal["en", "te"] = "en"
    localized_summary: str
    safety_disclaimer: str


class PrescriptionExtractRequest(BaseModel):
    """Request payload for POST /documents/{document_id}/extract-prescription."""

    language: Literal["en", "te"] = "en"
    confirm_as_prescription: bool = False
    force_refresh: bool = False


class MedicineCorrectionItem(BaseModel):
    """User-confirmed correction for an uncertain medicine name."""

    index: int = Field(..., ge=0)
    corrected_medicine_name: str = Field(..., min_length=2, max_length=120)


class PrescriptionCorrectionRequest(BaseModel):
    """Request payload for POST /documents/{document_id}/prescription/correct."""

    language: Literal["en", "te"] = "en"
    corrections: List[MedicineCorrectionItem] = Field(..., min_length=1, max_length=20)


class PrescriptionExtractionResponse(BaseModel):
    """Complete prescription extraction, verification, instructions, and medicine info."""

    prescription: PrescriptionData
    instruction_explanations: List[str] = Field(default_factory=list)
    medicine_info: List[MedicineInformationResponse] = Field(default_factory=list)
    interaction_notice: str
    language: Literal["en", "te"] = "en"
    analysis_timestamp: str
    cached: bool = False
