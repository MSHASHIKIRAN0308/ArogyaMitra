"""
Stage 4G: RLS-Enforced Repository for `public.document_uploads`.
"""

from __future__ import annotations

import logging
from typing import List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from supabase import Client

from app.schemas.documents import (
    DocumentRecord,
    ExtractedPage,
    StructuredReportData,
)
from app.schemas.prescription import PrescriptionExtractionResponse
from app.schemas.report_analysis import ReportAnalysisResponse

logger = logging.getLogger(__name__)


def validate_document_uuid(document_id: str) -> str:
    try:
        return str(UUID(document_id))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document_id format.",
        ) from exc


def _row_to_record(row: dict) -> DocumentRecord:
    summary = row.get("structured_summary") or {}
    pages_raw = summary.get("pages") or []
    pages = [ExtractedPage.model_validate(p) for p in pages_raw]
    structured_raw = summary.get("structured_data") or {}
    structured = StructuredReportData.model_validate(structured_raw)

    return DocumentRecord(
        document_id=str(row["id"]),
        user_id=str(row["user_id"]),
        file_name=str(row["file_name"]),
        file_type=str(row["file_type"]),
        storage_path=str(summary.get("storage_path") or ""),
        processing_status=summary.get("processing_status") or "completed",
        page_count=int(summary.get("page_count") or len(pages)),
        pages=pages,
        structured_data=structured,
        created_at=str(row.get("created_at") or ""),
        processed_at=summary.get("processed_at"),
    )


def save_document_record(
    client: Client,
    document_id: str,
    user_id: str,
    file_name: str,
    file_type: str,
    storage_path: str,
    processing_status: str,
    pages: List[ExtractedPage],
    structured_data: StructuredReportData,
    processed_at: str,
    conversation_id: Optional[str] = None,
) -> DocumentRecord:
    extracted_text = "\n\n".join(
        f"[Page {p.page_number}]\n{p.text}" for p in pages if p.text.strip()
    )
    structured_summary = {
        "storage_path": storage_path,
        "processing_status": processing_status,
        "page_count": len(pages),
        "pages": [p.model_dump() for p in pages],
        "structured_data": structured_data.model_dump(),
        "processed_at": processed_at,
    }

    payload = {
        "id": document_id,
        "user_id": user_id,
        "file_name": file_name,
        "file_type": file_type,
        "extracted_text": extracted_text,
        "structured_summary": structured_summary,
    }
    if conversation_id:
        payload["conversation_id"] = validate_document_uuid(conversation_id)

    res = client.table("document_uploads").insert(payload).execute()
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to save document metadata.",
        )
    return _row_to_record(res.data[0])


def list_user_documents(client: Client, user_id: str) -> List[DocumentRecord]:
    res = (
        client.table("document_uploads")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(50)
        .execute()
    )
    return [_row_to_record(row) for row in (res.data or [])]


def get_user_document(
    client: Client, user_id: str, document_id: str
) -> DocumentRecord:
    valid_id = validate_document_uuid(document_id)
    res = (
        client.table("document_uploads")
        .select("*")
        .eq("id", valid_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    return _row_to_record(res.data[0])


def delete_user_document(
    client: Client, user_id: str, document_id: str
) -> str:
    doc = get_user_document(client, user_id, document_id)
    client.table("document_uploads").delete().eq("id", doc.document_id).eq(
        "user_id", user_id
    ).execute()
    return doc.storage_path


def get_saved_document_analysis(
    client: Client, user_id: str, document_id: str, language: str = "en"
) -> Optional[ReportAnalysisResponse]:
    """Retrieve a previously persisted analysis from `structured_summary.analyses`."""
    valid_id = validate_document_uuid(document_id)
    res = (
        client.table("document_uploads")
        .select("structured_summary")
        .eq("id", valid_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    summary = res.data[0].get("structured_summary") or {}
    analyses = summary.get("analyses") or {}
    raw = analyses.get(language)
    if not raw:
        return None
    parsed = ReportAnalysisResponse.model_validate(raw)
    parsed.cached = True
    return parsed


def save_document_analysis(
    client: Client,
    user_id: str,
    document_id: str,
    analysis: ReportAnalysisResponse,
) -> None:
    """Persist analysis inside `document_uploads.structured_summary.analyses`."""
    valid_id = validate_document_uuid(document_id)
    res = (
        client.table("document_uploads")
        .select("structured_summary")
        .eq("id", valid_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    summary = dict(res.data[0].get("structured_summary") or {})
    analyses = dict(summary.get("analyses") or {})
    analyses[analysis.language] = analysis.model_dump(mode="json")
    summary["analyses"] = analyses

    client.table("document_uploads").update({"structured_summary": summary}).eq(
        "id", valid_id
    ).eq("user_id", user_id).execute()


def get_saved_prescription(
    client: Client, user_id: str, document_id: str, language: str = "en"
) -> Optional[PrescriptionExtractionResponse]:
    """Retrieve a previously persisted prescription extraction from `structured_summary.prescriptions`."""
    valid_id = validate_document_uuid(document_id)
    res = (
        client.table("document_uploads")
        .select("structured_summary")
        .eq("id", valid_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    summary = res.data[0].get("structured_summary") or {}
    prescriptions = summary.get("prescriptions") or {}
    raw = prescriptions.get(language)
    if not raw:
        return None
    parsed = PrescriptionExtractionResponse.model_validate(raw)
    parsed.cached = True
    return parsed


def save_prescription(
    client: Client,
    user_id: str,
    document_id: str,
    result: PrescriptionExtractionResponse,
) -> None:
    """Persist prescription extraction inside `document_uploads.structured_summary.prescriptions`."""
    valid_id = validate_document_uuid(document_id)
    res = (
        client.table("document_uploads")
        .select("structured_summary")
        .eq("id", valid_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    if not res.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    summary = dict(res.data[0].get("structured_summary") or {})
    prescriptions = dict(summary.get("prescriptions") or {})
    prescriptions[result.language] = result.model_dump(mode="json")
    summary["prescriptions"] = prescriptions

    client.table("document_uploads").update({"structured_summary": summary}).eq(
        "id", valid_id
    ).eq("user_id", user_id).execute()
