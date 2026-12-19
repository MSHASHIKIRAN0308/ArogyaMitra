import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, require_authenticated_user
from app.main import app
from app.schemas.documents import (
    DocumentRecord,
    ExtractedPage,
    LabTestResult,
    StructuredReportData,
)
from app.schemas.prescription import (
    ConfidenceLevel,
    DocumentType,
    PrescriptionData,
    PrescriptionMedicineItem,
)
from app.services.document_classifier import classify_medical_document


def _make_doc(doc_id: str, name: str, text: str, tests=None) -> DocumentRecord:
    return DocumentRecord(
        document_id=doc_id,
        user_id="user-1",
        file_name=name,
        file_type="image/jpeg",
        file_size_bytes=2048,
        storage_path=f"user-1/{doc_id}.jpg",
        processing_status="completed",
        page_count=1,
        pages=[ExtractedPage(page_number=1, text=text, extraction_method="ocr")],
        structured_data=StructuredReportData(test_results=tests or []),
        created_at="2026-12-19T00:00:00Z",
    )


class TestDocumentClassificationAndRoutingFix(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        app.dependency_overrides[require_authenticated_user] = lambda: AuthenticatedUser(
            user_id="user-1", email="test@example.com", access_token="tok"
        )

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_all_document_categories_classified_accurately(self) -> None:
        lab = _make_doc(
            "lab-1",
            "blood_panel.jpg",
            "Laboratory Report\nHemoglobin 12.1 g/dL (12.0 - 15.5)\n"
            "Blood Sugar Fasting 142 mg/dL (70 - 99)\nCreatinine 1.1 mg/dL\n"
            "Uric Acid 5.8 mg/dL\nCalcium 9.4 mg/dL\nBilirubin Total 0.9 mg/dL\n"
            "Sodium 140 mEq/L\nPotassium 4.2 mEq/L\nChloride 101 mEq/L",
            tests=[
                LabTestResult(test_name="Hemoglobin", observed_value="12.1", unit="g/dL", reference_range="12.0 - 15.5", page_number=1),
                LabTestResult(test_name="Blood Sugar", observed_value="142", unit="mg/dL", reference_range="70 - 99", page_number=1),
            ],
        )
        rx = _make_doc(
            "rx-1",
            "prescription.jpg",
            "Dr. R. Sharma, MBBS\nRx:\n1. Tab. Dolo 650 mg - 1 tab OD after food x 5 days\n"
            "2. Cap. Pan-D - 1-0-0 before breakfast x 5 days",
        )
        rad = _make_doc(
            "rad-1",
            "chest_xray.pdf",
            "Radiology Report\nChest X-Ray PA View\nFindings: Clear lung fields.\nImpression: Normal study.",
        )
        cert = _make_doc(
            "cert-1",
            "cert.pdf",
            "Medical Certificate\nTo whomsoever it may concern: I hereby certify the patient is unfit for duty and rest advised for 3 days.",
        )
        dis = _make_doc(
            "dis-1",
            "discharge.pdf",
            "Discharge Summary\nDate of Admission: 10/12/2026\nDate of Discharge: 13/12/2026\nHospital Course: Stable.",
        )
        blank = _make_doc("unk-1", "blur.jpg", "   ")

        self.assertEqual(classify_medical_document(lab).document_type, "laboratory_report")
        self.assertEqual(classify_medical_document(lab).confidence, "high")
        self.assertEqual(classify_medical_document(rx).document_type, "medical_prescription")
        self.assertEqual(classify_medical_document(rad).document_type, "radiology_report")
        self.assertEqual(classify_medical_document(cert).document_type, "medical_certificate")
        self.assertEqual(classify_medical_document(dis).document_type, "discharge_summary")
        self.assertEqual(classify_medical_document(blank).document_type, "unknown_document")

    @patch("app.api.documents.save_document_analysis")
    @patch("app.api.documents.list_user_documents")
    @patch("app.api.documents.get_saved_document_analysis")
    @patch("app.api.documents.get_user_document")
    @patch("app.api.documents.get_user_supabase_client")
    @patch("app.api.documents.extract_prescription_from_document")
    def test_lab_report_smart_analyze_routes_to_stage5a_not_prescription(
        self,
        mock_rx_extract: MagicMock,
        mock_supa: MagicMock,
        mock_get_doc: MagicMock,
        mock_get_saved: MagicMock,
        mock_list_docs: MagicMock,
        mock_save: MagicMock,
    ) -> None:
        lab = _make_doc(
            "lab-1",
            "blood_panel.jpg",
            "Laboratory Report Hemoglobin 12.1 g/dL Blood Sugar 142 mg/dL Creatinine 1.1 Uric Acid 5.8 Calcium 9.4 Bilirubin 0.9 Sodium 140 Potassium 4.2 Chloride 101",
            tests=[
                LabTestResult(test_name="Hemoglobin", observed_value="12.1", unit="g/dL", reference_range="12.0 - 15.5", page_number=1),
                LabTestResult(test_name="Blood Sugar", observed_value="142", unit="mg/dL", reference_range="70 - 99", page_number=1),
                LabTestResult(test_name="Creatinine", observed_value="1.1", unit="mg/dL", reference_range="0.6 - 1.2", page_number=1),
            ],
        )
        mock_supa.return_value = MagicMock()
        mock_get_doc.return_value = lab
        mock_get_saved.return_value = None
        mock_list_docs.return_value = [lab]

        with patch("app.api.documents.analyze_medical_report") as mock_analyze:
            mock_analyze.return_value = MagicMock(model_dump=lambda: {"document_id": "lab-1", "total_tests": 3})
            resp = self.client.post("/documents/lab-1/smart-analyze", json={"language": "en"})
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertEqual(body["document_type"], "laboratory_report")
            self.assertEqual(body["workflow"], "lab_report")
            self.assertIsNotNone(body["analysis"])
            self.assertIsNone(body["prescription"])
            mock_rx_extract.assert_not_called()

    @patch("app.api.documents.get_saved_prescription")
    @patch("app.api.documents.get_user_document")
    @patch("app.api.documents.get_user_supabase_client")
    @patch("app.api.documents.extract_prescription_from_document")
    def test_extract_prescription_on_lab_report_returns_not_a_prescription(
        self,
        mock_rx_extract: MagicMock,
        mock_supa: MagicMock,
        mock_get_doc: MagicMock,
        mock_get_saved_rx: MagicMock,
    ) -> None:
        lab = _make_doc(
            "lab-2",
            "panel.jpg",
            "Laboratory Report Hemoglobin 12.1 g/dL Blood Sugar 142 mg/dL Creatinine 1.1 Sodium 140 Potassium 4.2 Chloride 101",
            tests=[LabTestResult(test_name="Hemoglobin", observed_value="12.1", unit="g/dL", reference_range="12.0 - 15.5", page_number=1)],
        )
        mock_supa.return_value = MagicMock()
        mock_get_doc.return_value = lab
        mock_get_saved_rx.return_value = None

        resp = self.client.post("/documents/lab-2/extract-prescription", json={"language": "en"})
        self.assertEqual(resp.status_code, 200)
        rx_body = resp.json()["prescription"]
        self.assertEqual(rx_body["recognition_status"], "not_a_prescription")
        self.assertEqual(rx_body["document_type"], "laboratory_report")
        mock_rx_extract.assert_not_called()

    @patch("app.api.documents.download_private_document")
    @patch("app.api.documents.save_prescription")
    @patch("app.api.documents.get_saved_prescription")
    @patch("app.api.documents.get_user_document")
    @patch("app.api.documents.get_user_supabase_client")
    @patch("app.api.documents.extract_prescription_from_document")
    def test_prescription_smart_analyze_routes_to_stage5b(
        self,
        mock_rx_extract: MagicMock,
        mock_supa: MagicMock,
        mock_get_doc: MagicMock,
        mock_get_saved_rx: MagicMock,
        mock_save_rx: MagicMock,
        mock_download: MagicMock,
    ) -> None:
        rx_doc = _make_doc(
            "rx-2",
            "rx.jpg",
            "Dr. K. Rao\nRx:\nTab. Dolo 650 mg OD after food x 5 days\nCap. Pan-D 1-0-0 before food x 5 days",
        )
        mock_supa.return_value = MagicMock()
        mock_get_doc.return_value = rx_doc
        mock_get_saved_rx.return_value = None
        mock_download.return_value = b"fake-bytes"
        mock_rx_extract.return_value = PrescriptionData(
            document_id="rx-2",
            document_type=DocumentType.PRINTED_PRESCRIPTION,
            classification_confidence=ConfidenceLevel.HIGH,
            recognition_status="recognized",
            requires_user_confirmation=False,
            medicines=[
                PrescriptionMedicineItem(
                    medicine_name_as_written="Dolo 650",
                    strength="650 mg",
                    extraction_confidence=ConfidenceLevel.HIGH,
                )
            ],
        )

        resp = self.client.post("/documents/rx-2/smart-analyze", json={"language": "en"})
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["document_type"], "medical_prescription")
        self.assertEqual(body["workflow"], "prescription")
        self.assertIsNotNone(body["prescription"])
        self.assertIsNone(body["analysis"])

    @patch("app.api.documents.get_user_document")
    @patch("app.api.documents.get_user_supabase_client")
    def test_unreadable_document_requests_clarification(
        self, mock_supa: MagicMock, mock_get_doc: MagicMock
    ) -> None:
        mock_supa.return_value = MagicMock()
        mock_get_doc.return_value = _make_doc("unk-2", "blur.jpg", "   ")
        resp = self.client.post("/documents/unk-2/smart-analyze", json={"language": "en"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["workflow"], "needs_clarification")
        self.assertEqual(resp.json()["document_type"], "unknown_document")


if __name__ == "__main__":
    unittest.main()
