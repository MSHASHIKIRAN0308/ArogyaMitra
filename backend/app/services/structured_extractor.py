"""
Stage 4G: Structured Medical Report Extraction via Gemini.

Extracts structured fields (patient_name, report_date, facility_name,
test_results, observations) strictly from the extracted PDF/OCR text.
Validates extracted values against the source text to prevent fabrication.
"""

from __future__ import annotations

import json
import logging
import re
from typing import List

from google import genai
from google.genai import types as genai_types

from app.core.config import get_settings
from app.schemas.documents import ExtractedPage, LabTestResult, StructuredReportData

logger = logging.getLogger(__name__)


def _value_present_in_source(value: str | None, source_lower: str) -> bool:
    """Verify an extracted observed value appears in the source extracted text."""
    if not value:
        return True
    cleaned = re.sub(r"\s+", " ", value.strip().lower())
    if not cleaned:
        return True
    if cleaned in source_lower:
        return True
    # Also check numeric tokens (e.g., "13.8" from "13.8 g/dL")
    nums = re.findall(r"\d+(?:\.\d+)?", cleaned)
    return bool(nums) and all(n in source_lower for n in nums)


def extract_structured_report(
    pages: List[ExtractedPage],
) -> tuple[StructuredReportData, bool]:
    """
    Use Gemini to parse page-numbered extracted text into StructuredReportData.
    Returns (StructuredReportData, gemini_succeeded).
    """
    non_empty_pages = [p for p in pages if p.text.strip()]
    if not non_empty_pages:
        return StructuredReportData(), False

    settings = get_settings()
    if not settings.is_gemini_configured:
        return StructuredReportData(), False

    combined_text = "\n\n".join(
        f"[Page {p.page_number}]\n{p.text}" for p in non_empty_pages
    )[:16000]
    source_lower = re.sub(r"\s+", " ", combined_text.lower())

    system_prompt = (
        "You are a strict medical document parser.\n"
        "Extract ONLY facts explicitly present in the provided report text.\n"
        "Rules:\n"
        "1. NEVER invent, estimate, or guess missing values, units, or reference ranges.\n"
        "2. Use null for any field not explicitly present in the text.\n"
        "3. Do NOT confuse observed patient values with reference ranges.\n"
        "4. Preserve exact units and abnormal flags (e.g., High, Low, H, L) only if explicitly stated.\n"
        "5. Include the 1-based page_number where each test result appears.\n"
        "Return valid JSON matching the requested schema."
    )

    client = genai.Client(
        api_key=settings.clean_gemini_api_key,
        http_options=genai_types.HttpOptions(
            timeout=settings.gemini_timeout_seconds * 1000
        ),
    )

    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=combined_text,
            config=genai_types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.0,
                response_mime_type="application/json",
                response_schema=StructuredReportData,
            ),
        )
        raw_json = (getattr(response, "text", None) or "").strip()
        if not raw_json:
            return StructuredReportData(), False

        parsed = StructuredReportData.model_validate(json.loads(raw_json))

        # Validate observed values against source text to prevent fabrication
        validated_results: List[LabTestResult] = []
        for item in parsed.test_results:
            obs = (
                item.observed_value
                if _value_present_in_source(item.observed_value, source_lower)
                else None
            )
            validated_results.append(
                LabTestResult(
                    test_name=item.test_name,
                    observed_value=obs,
                    unit=item.unit,
                    reference_range=item.reference_range,
                    abnormal_flag=item.abnormal_flag,
                    page_number=item.page_number,
                )
            )
        parsed.test_results = validated_results
        parsed.ocr_disclaimer = StructuredReportData().ocr_disclaimer
        return parsed, True
    except Exception as exc:
        logger.warning("Structured extraction failed: %s", type(exc).__name__)
        return StructuredReportData(), False
