import io
import json
import unittest
from unittest.mock import MagicMock, patch

import fitz
import pytesseract
from fastapi.testclient import TestClient
from PIL import Image

from app.core.auth import AuthenticatedUser, require_authenticated_user
from app.main import app
from app.rag.retriever import RetrievedChunk, SourceCitation
from app.schemas.documents import (
    DocumentRecord,
    ExtractedPage,
    LabTestResult,
    StructuredReportData,
)
from app.services.document_extractor import extract_document_pages
from app.services.structured_extractor import extract_structured_report


def make_synthetic_pdf(pages_text: list[str]) -> bytes:
    doc = fitz.open()
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def make_synthetic_image(fmt: str = "PNG") -> bytes:
    img = Image.new("RGB", (200, 80), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


class TestStage4GDocuments(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        app.dependency_overrides.clear()

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def _auth_as(self, user_id: str = "user-a") -> None:
        app.dependency_overrides[require_authenticated_user] = lambda: AuthenticatedUser(
            user_id=user_id, email=f"{user_id}@test.local", access_token="tok"
        )

    def test_authentication_enforced_on_all_document_endpoints(self) -> None:
        pdf = make_synthetic_pdf(["Synthetic lab report text exceeding forty characters for test."])
        self.assertEqual(
            self.client.post("/documents/upload", files={"file": ("r.pdf", pdf, "application/pdf")}).status_code,
            401,
        )
        self.assertEqual(self.client.get("/documents").status_code, 401)
        self.assertEqual(
            self.client.get("/documents/11111111-1111-1111-1111-111111111111").status_code,
            401,
        )
        self.assertEqual(
            self.client.get("/documents/11111111-1111-1111-1111-111111111111/status").status_code,
            401,
        )
        self.assertEqual(
            self.client.delete("/documents/11111111-1111-1111-1111-111111111111").status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/documents/11111111-1111-1111-1111-111111111111/ask",
                json={"question": "Explain this report", "language": "en"},
            ).status_code,
            401,
        )

    def test_invalid_oversized_and_corrupted_file_rejection(self) -> None:
        self._auth_as()
        # Unsupported text file disguised as PDF
        r_bad = self.client.post(
            "/documents/upload",
            files={"file": ("fake.pdf", b"plain text not a pdf", "application/pdf")},
        )
        self.assertEqual(r_bad.status_code, 415)

        # Corrupted PDF header
        r_corrupt_pdf = self.client.post(
            "/documents/upload",
            files={"file": ("broken.pdf", b"%PDF-1.4 broken bytes", "application/pdf")},
        )
        self.assertEqual(r_corrupt_pdf.status_code, 400)

        # Corrupted PNG header
        r_corrupt_png = self.client.post(
            "/documents/upload",
            files={"file": ("broken.png", b"\x89PNG\r\n\x1a\nbad", "image/png")},
        )
        self.assertEqual(r_corrupt_png.status_code, 400)

        # Oversized (> 10MB)
        oversized = b"%PDF-1.4" + b"0" * (10 * 1024 * 1024 + 10)
        r_big = self.client.post(
            "/documents/upload",
            files={"file": ("big.pdf", oversized, "application/pdf")},
        )
        self.assertEqual(r_big.status_code, 413)

    def test_multipage_pdf_extraction_preserves_page_numbers(self) -> None:
        pdf = make_synthetic_pdf([
            "Synthetic Lab Report Page 1: Patient A, Hemoglobin 13.8 g/dL (Ref 13.0-17.0).",
            "Synthetic Lab Report Page 2: Fasting Glucose 108 mg/dL (Ref 70-99) High.",
        ])
        pages = extract_document_pages(pdf, "application/pdf")
        self.assertEqual(len(pages), 2)
        self.assertEqual(pages[0].page_number, 1)
        self.assertEqual(pages[0].extraction_method, "pdf_text")
        self.assertIn("13.8", pages[0].text)
        self.assertEqual(pages[1].page_number, 2)
        self.assertIn("108", pages[1].text)

    @patch("app.services.document_extractor.pytesseract.image_to_string")
    def test_scanned_pdf_and_image_ocr_fallback(self, mock_ocr: MagicMock) -> None:
        mock_ocr.return_value = "Hemoglobin 12.1 g/dL"
        blank_pdf = make_synthetic_pdf([""])
        pages = extract_document_pages(blank_pdf, "application/pdf")
        self.assertEqual(pages[0].extraction_method, "ocr")
        self.assertIn("12.1", pages[0].text)

        png_bytes = make_synthetic_image("PNG")
        png_pages = extract_document_pages(png_bytes, "image/png")
        self.assertEqual(png_pages[0].extraction_method, "ocr")

        jpg_bytes = make_synthetic_image("JPEG")
        jpg_pages = extract_document_pages(jpg_bytes, "image/jpeg")
        self.assertEqual(jpg_pages[0].extraction_method, "ocr")

    @patch("app.services.document_extractor.pytesseract.image_to_string")
    def test_missing_tesseract_binary_handled_gracefully(self, mock_ocr: MagicMock) -> None:
        mock_ocr.side_effect = pytesseract.TesseractNotFoundError()
        png_bytes = make_synthetic_image("PNG")
        pages = extract_document_pages(png_bytes, "image/png")
        self.assertEqual(pages[0].extraction_method, "unavailable")
        self.assertEqual(pages[0].text, "")
        self.assertIsNotNone(pages[0].warning)

    @patch("app.api.documents.delete_private_document")
    @patch("app.api.documents.extract_document_pages")
    @patch("app.api.documents.upload_private_document")
    def test_upload_endpoint_returns_422_when_ocr_unavailable(
        self,
        mock_upload: MagicMock,
        mock_extract: MagicMock,
        mock_del: MagicMock,
    ) -> None:
        self._auth_as("user-a")
        mock_upload.return_value = "user-a/doc-1/scan.png"
        mock_extract.return_value = [
            ExtractedPage(
                page_number=1,
                extraction_method="unavailable",
                text="",
                warning="OCR engine (Tesseract) is not installed on the server.",
            )
        ]

        png_bytes = make_synthetic_image("PNG")
        resp = self.client.post(
            "/documents/upload", files={"file": ("scan.png", png_bytes, "image/png")}
        )
        self.assertEqual(resp.status_code, 422)
        self.assertIn("tesseract", resp.json()["detail"].lower())
        mock_del.assert_called_once_with("user-a/doc-1/scan.png")

    @patch("app.services.structured_extractor.genai.Client")
    def test_structured_extraction_validates_against_hallucination(self, mock_genai: MagicMock) -> None:
        pages = [
            ExtractedPage(
                page_number=1,
                extraction_method="pdf_text",
                text="Hemoglobin: 13.8 g/dL (Reference: 13.0 - 17.0)",
            )
        ]
        # Mock Gemini returning one valid value and one hallucinated value ("999.9")
        mock_payload = {
            "patient_name": None,
            "report_date": None,
            "facility_name": None,
            "test_results": [
                {
                    "test_name": "Hemoglobin",
                    "observed_value": "13.8",
                    "unit": "g/dL",
                    "reference_range": "13.0 - 17.0",
                    "abnormal_flag": None,
                    "page_number": 1,
                },
                {
                    "test_name": "Invented Test",
                    "observed_value": "999.9",
                    "unit": None,
                    "reference_range": None,
                    "abnormal_flag": None,
                    "page_number": 1,
                },
            ],
            "observations": [],
        }
        mock_genai.return_value.models.generate_content.return_value = MagicMock(
            text=json.dumps(mock_payload)
        )

        structured, ok = extract_structured_report(pages)
        self.assertTrue(ok)
        self.assertEqual(structured.test_results[0].observed_value, "13.8")
        self.assertEqual(structured.test_results[0].unit, "g/dL")
        self.assertIsNone(structured.test_results[1].observed_value)

    @patch("app.api.documents.save_document_record")
    @patch("app.api.documents.ensure_profile_exists")
    @patch("app.api.documents.get_user_supabase_client")
    @patch("app.api.documents.extract_structured_report")
    @patch("app.api.documents.upload_private_document")
    def test_valid_pdf_upload_endpoint(
        self,
        mock_upload: MagicMock,
        mock_struct: MagicMock,
        mock_client: MagicMock,
        mock_prof: MagicMock,
        mock_save: MagicMock,
    ) -> None:
        self._auth_as("user-a")
        mock_upload.return_value = "user-a/doc-1/report.pdf"
        mock_struct.return_value = (StructuredReportData(), True)
        mock_save.return_value = DocumentRecord(
            document_id="11111111-1111-1111-1111-111111111111",
            user_id="user-a",
            file_name="report.pdf",
            file_type="application/pdf",
            storage_path="user-a/doc-1/report.pdf",
            processing_status="completed",
            page_count=1,
            pages=[ExtractedPage(page_number=1, extraction_method="pdf_text", text="Sample lab report text with Hemoglobin 13.8 g/dL.")],
            structured_data=StructuredReportData(),
            created_at="2026-12-16T00:00:00Z",
            processed_at="2026-12-16T00:00:00Z",
        )

        pdf = make_synthetic_pdf(["Sample lab report text with Hemoglobin 13.8 g/dL."])
        resp = self.client.post("/documents/upload", files={"file": ("report.pdf", pdf, "application/pdf")})
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["processing_status"], "completed")

    @patch("app.api.documents.delete_private_document")
    @patch("app.api.documents.delete_user_document")
    @patch("app.api.documents.get_user_supabase_client")
    def test_secure_document_deletion(
        self, mock_client: MagicMock, mock_del_db: MagicMock, mock_del_file: MagicMock
    ) -> None:
        self._auth_as("user-a")
        mock_del_db.return_value = "user-a/doc-1/report.pdf"
        resp = self.client.delete("/documents/11111111-1111-1111-1111-111111111111")
        self.assertEqual(resp.status_code, 200)
        mock_del_file.assert_called_once_with("user-a/doc-1/report.pdf")

    @patch("app.api.documents.get_saved_prescription", return_value=None)
    @patch("app.api.documents.genai.Client")
    @patch("app.api.documents.retrieve_medical_knowledge")
    @patch("app.api.documents.get_user_document")
    @patch("app.api.documents.get_user_supabase_client")
    def test_ask_about_document_en_and_te_with_rag(
        self,
        mock_client: MagicMock,
        mock_get_doc: MagicMock,
        mock_rag: MagicMock,
        mock_genai: MagicMock,
        mock_saved_rx: MagicMock,
    ) -> None:
        self._auth_as("user-a")
        mock_get_doc.return_value = DocumentRecord(
            document_id="11111111-1111-1111-1111-111111111111",
            user_id="user-a",
            file_name="lab.pdf",
            file_type="application/pdf",
            storage_path="user-a/doc-1/lab.pdf",
            processing_status="completed",
            page_count=1,
            pages=[ExtractedPage(page_number=1, extraction_method="pdf_text", text="A1C: 6.1%")],
            structured_data=StructuredReportData(
                test_results=[LabTestResult(test_name="A1C", observed_value="6.1", unit="%", page_number=1)]
            ),
            created_at="2026-12-16T00:00:00Z",
        )
        mock_rag.return_value = (
            [RetrievedChunk(id="1", title="A1C", source_name="NIH MedQuAD", source_url="https://medlineplus.gov/a1c.html", license="CC BY 4.0", chunk_index=0, content="A1C measures 3-month blood sugar.", similarity=0.88)],
            [SourceCitation(title="A1C", source_name="NIH MedQuAD", source_url="https://medlineplus.gov/a1c.html", license="CC BY 4.0", similarity=0.88)],
        )
        mock_genai.return_value.models.generate_content.return_value = MagicMock(
            text="On [Report Page 1], your A1C is 6.1%."
        )

        r_en = self.client.post(
            "/documents/11111111-1111-1111-1111-111111111111/ask",
            json={"question": "What is my A1C?", "language": "en"},
        )
        self.assertEqual(r_en.status_code, 200)
        self.assertEqual(r_en.json()["report_pages_referenced"], [1])
        self.assertEqual(len(r_en.json()["sources"]), 1)

        r_te = self.client.post(
            "/documents/11111111-1111-1111-1111-111111111111/ask",
            json={"question": "నా A1C విలువ ఎంత?", "language": "te"},
        )
        self.assertEqual(r_te.status_code, 200)


if __name__ == "__main__":
    unittest.main()
