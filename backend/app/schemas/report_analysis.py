from enum import Enum
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

from app.schemas.chat import RagSource


class RangeAssessment(str, Enum):
    """Deterministic assessment against the report's stated reference range."""

    BELOW = "below_reference_range"
    WITHIN = "within_reference_range"
    ABOVE = "above_reference_range"
    UNINTERPRETABLE = "uninterpretable"


class ComparisonTrend(str, Enum):
    """Safe numerical trend across compatible historical reports."""

    INCREASED = "increased"
    DECREASED = "decreased"
    STABLE = "approximately_stable"
    NOT_COMPARABLE = "not_comparable"


class HistoricalComparisonItem(BaseModel):
    """Safe comparison foundation between current and prior uploaded reports."""

    test_name: str
    current_value: Optional[str] = None
    previous_value: Optional[str] = None
    unit: Optional[str] = None
    current_report_date: Optional[str] = None
    previous_report_date: Optional[str] = None
    previous_document_id: str
    current_page_number: Optional[int] = None
    previous_page_number: Optional[int] = None
    trend: ComparisonTrend
    note: str


class TestAnalysisItem(BaseModel):
    """Evidence-grounded analysis for a single extracted test result."""

    test_name: str
    observed_value: Optional[str] = None
    unit: Optional[str] = None
    reference_range: Optional[str] = None
    original_abnormal_flag: Optional[str] = None
    range_assessment: RangeAssessment
    explanation: str
    clinical_context: str
    limitations: List[str] = Field(default_factory=list)
    page_number: Optional[int] = None
    sources: List[RagSource] = Field(default_factory=list)


class ReportAnalysisRequest(BaseModel):
    """Request payload for POST /documents/{document_id}/analyze."""

    language: Literal["en", "te"] = "en"
    force_refresh: bool = False


class ReportAnalysisResponse(BaseModel):
    """Validated structured response for advanced medical report analysis."""

    document_id: str
    language: Literal["en", "te"] = "en"
    report_overview: str
    total_tests: int
    within_reference_range_count: int
    outside_reference_range_count: int
    uninterpretable_count: int
    test_analyses: List[TestAnalysisItem] = Field(default_factory=list)
    report_observations: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    questions_for_healthcare_professional: List[str] = Field(default_factory=list)
    historical_comparisons: List[HistoricalComparisonItem] = Field(default_factory=list)
    safety_disclaimer: str
    analysis_timestamp: str
    cached: bool = False
