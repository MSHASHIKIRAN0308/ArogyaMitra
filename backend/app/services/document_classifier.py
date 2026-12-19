"""
Centralized Medical Document Classification & Routing Service.

Supported categories:
1. laboratory_report
2. medical_prescription
3. radiology_report
4. medical_imaging
5. discharge_summary
6. medical_certificate
7. other_medical_document
8. unknown_document

Never classifies a document as a prescription merely because it is a medical document.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Literal

from app.schemas.documents import DocumentRecord

CanonicalDocumentType = Literal[
    "laboratory_report",
    "medical_prescription",
    "radiology_report",
    "medical_imaging",
    "discharge_summary",
    "medical_certificate",
    "other_medical_document",
    "unknown_document",
]

RoutingWorkflow = Literal[
    "lab_report",
    "prescription",
    "radiology",
    "medical_imaging",
    "discharge_summary",
    "medical_certificate",
    "general_medical",
    "needs_clarification",
]

_LAB_STRONG_TERMS = (
    "laboratory report", "lab report", "test report", "pathology", "biochemistry",
    "hematology", "haematology", "reference range", "biological ref", "observed value",
    "specimen", "serum", "plasma", "whole blood", "fasting blood sugar", "blood sugar",
    "hemoglobin", "haemoglobin", "creatinine", "uric acid", "calcium", "bilirubin",
    "sodium", "potassium", "chloride", "hba1c", "sgpt", "sgot", "egfr", "urea",
    "platelet", "wbc", "rbc", "tsh", "cholesterol", "triglycerides", "ldl", "hdl",
    "mg/dl", "mmol/l", "g/dl", "meq/l", "u/l", "uiu/ml", "complete blood count", "cbc",
)

_RX_STRONG_TERMS = (
    "prescription", "rx", "tab.", "cap.", "syr.", "tablet", "capsule", "syrup",
    "after food", "before food", "before breakfast", "at bedtime", "sos", "prn",
    "once daily", "twice daily", "thrice daily", "1-0-1", "1-1-1", "1-0-0", "0-0-1",
    "dispense", "refill", "sig:", "days", "x 5 days", "x 7 days", "x 3 days",
)

_RADIOLOGY_TERMS = (
    "radiology", "x-ray", "xray", "ct scan", "computed tomography", "mri",
    "ultrasound", "usg", "sonography", "mammogram", "doppler", "impression",
    "findings:", "technique:", "radiologist",
)

_IMAGING_TERMS = (
    "ecg", "ekg", "electrocardiogram", "echocardiogram", "2d echo",
    "sinus rhythm", "qtc", "qrs", "pr interval", "fundus image", "dermoscopy",
)

_DISCHARGE_TERMS = (
    "discharge summary", "date of admission", "date of discharge",
    "hospital course", "condition at discharge", "course in hospital",
    "admitted with", "follow-up instructions",
)

_CERTIFICATE_TERMS = (
    "medical certificate", "to whomsoever it may concern", "hereby certify",
    "unfit for duty", "fit to resume", "medical leave", "rest advised for",
    "fitness certificate",
)


@dataclass(frozen=True)
class DocumentClassificationResult:
    document_type: CanonicalDocumentType
    confidence: Literal["high", "medium", "low"]
    recommended_workflow: RoutingWorkflow
    reason: str
    scores: Dict[str, int] = field(default_factory=dict)


def _count_matches(text: str, terms: tuple[str, ...]) -> int:
    hits = 0
    for term in terms:
        if len(term) <= 3 and term.isascii() and term.isalpha():
            if re.search(rf"\b{re.escape(term)}\b", text):
                hits += 1
        elif term in text:
            hits += 1
    return hits


def classify_medical_document(doc: DocumentRecord) -> DocumentClassificationResult:
    """Classify an uploaded document using extracted text and structured lab results."""
    parts = [doc.file_name or ""]
    for p in doc.pages:
        if p.text and p.text.strip():
            parts.append(p.text)
    if doc.structured_data and doc.structured_data.test_results:
        for tr in doc.structured_data.test_results:
            parts.append(f"{tr.test_name} {tr.observed_value or ''} {tr.unit or ''} {tr.reference_range or ''}")

    corpus = " ".join(parts).lower()
    if len(re.findall(r"[a-z0-9]", corpus)) < 10:
        return DocumentClassificationResult(
            document_type="unknown_document",
            confidence="low",
            recommended_workflow="needs_clarification",
            reason="Insufficient readable text extracted from the document.",
            scores={},
        )

    lab_score = _count_matches(corpus, _LAB_STRONG_TERMS)
    if doc.structured_data and len(doc.structured_data.test_results) >= 2:
        lab_score += min(4, len(doc.structured_data.test_results))

    rx_score = _count_matches(corpus, _RX_STRONG_TERMS)
    if re.search(r"\bdr\.?\s+[a-z]", corpus) and rx_score >= 1:
        rx_score += 1

    rad_score = _count_matches(corpus, _RADIOLOGY_TERMS)
    img_score = _count_matches(corpus, _IMAGING_TERMS)
    dis_score = _count_matches(corpus, _DISCHARGE_TERMS)
    cert_score = _count_matches(corpus, _CERTIFICATE_TERMS)

    scores: Dict[str, int] = {
        "laboratory_report": lab_score,
        "medical_prescription": rx_score,
        "radiology_report": rad_score,
        "medical_imaging": img_score,
        "discharge_summary": dis_score,
        "medical_certificate": cert_score,
    }

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    best_type, best_score = ranked[0]
    second_score = ranked[1][1]

    workflow_map: Dict[str, RoutingWorkflow] = {
        "laboratory_report": "lab_report",
        "medical_prescription": "prescription",
        "radiology_report": "radiology",
        "medical_imaging": "medical_imaging",
        "discharge_summary": "discharge_summary",
        "medical_certificate": "medical_certificate",
    }

    if best_score == 0:
        return DocumentClassificationResult(
            document_type="unknown_document",
            confidence="low",
            recommended_workflow="needs_clarification",
            reason="No strong laboratory, prescription, radiology, discharge, or certificate markers detected.",
            scores=scores,
        )

    # Strong guard: never classify a document as a prescription when lab markers dominate
    if best_type == "medical_prescription" and lab_score >= 3 and lab_score >= rx_score:
        best_type = "laboratory_report"
        best_score = lab_score

    if best_score >= 4 and best_score >= second_score + 2:
        conf: Literal["high", "medium", "low"] = "high"
    elif best_score >= 2 and best_score > second_score:
        conf = "medium"
    else:
        conf = "low"

    return DocumentClassificationResult(
        document_type=best_type,  # type: ignore[arg-type]
        confidence=conf,
        recommended_workflow=workflow_map[best_type],
        reason=f"Matched {best_score} domain marker(s) for {best_type.replace('_', ' ')}.",
        scores=scores,
    )
