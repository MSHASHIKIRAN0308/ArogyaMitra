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
from app.services.gemini_service import build_system_instruction
from app.services.medical_intent import (
    classify_medical_intent,
    detect_report_panels,
    is_prescription_query,
)


def _make_doc(
    doc_id: str,
    file_name: str,
    page_text: str,
    tests: list[LabTestResult],
    report_date: str | None = "2026-12-01",
) -> DocumentRecord:
    return DocumentRecord(
        document_id=doc_id,
        user_id="user-1",
        file_name=file_name,
        file_type="pdf",
        file_size_bytes=2048,
        storage_path=f"user-1/{doc_id}.pdf",
        processing_status="completed",
        page_count=1,
        pages=[ExtractedPage(page_number=1, text=page_text, extraction_method="pdf_text")],
        structured_data=StructuredReportData(report_date=report_date, test_results=tests),
        created_at="2026-12-01T00:00:00Z",
    )


class TestUniversalMedicalIntentAndPanels(unittest.TestCase):
    def test_intent_classification_across_domains(self) -> None:
        # 1. Common symptoms
        self.assertEqual(
            classify_medical_intent("I have fever and headache since morning"),
            "symptom_guidance",
        )
        # 2. Chronic disease
        self.assertEqual(
            classify_medical_intent("How does Type 2 diabetes affect kidneys?"),
            "chronic_disease",
        )
        # 3. Complex disease
        self.assertEqual(
            classify_medical_intent("What is rheumatoid arthritis and how is it evaluated?"),
            "complex_disease",
        )
        # 4. Report interpretation (ECG / HbA1c / Thyroid)
        self.assertEqual(
            classify_medical_intent("What does this ECG result mean?"),
            "report_interpretation",
        )
        self.assertEqual(
            classify_medical_intent("Why is my HbA1c high?", has_document=True),
            "report_interpretation",
        )
        # 5. Prescription explanation (English + Teluglish)
        self.assertEqual(
            classify_medical_intent("Ee tablet enduku use chestaru?"),
            "prescription_explanation",
        )
        self.assertEqual(
            classify_medical_intent("Can you explain my prescription?"),
            "prescription_explanation",
        )
        # 6. Medicine safety (pediatric / minor)
        self.assertEqual(
            classify_medical_intent("Is ibuprofen safe to take for a child with fever?"),
            "medicine_safety",
        )
        # 7. Preventive health
        self.assertEqual(
            classify_medical_intent("What diet and vaccination help prevent liver issues?"),
            "preventive_health",
        )
        # 8. Follow-up with history
        self.assertEqual(
            classify_medical_intent("What should I ask my doctor?", has_history=True),
            "follow_up",
        )

    def test_prescription_routing_does_not_capture_lab_or_ecg_reports(self) -> None:
        self.assertFalse(is_prescription_query("Why is my HbA1c high?"))
        self.assertFalse(is_prescription_query("What does this ECG result mean?"))
        self.assertFalse(is_prescription_query("Can you explain my father's thyroid report?"))
        self.assertFalse(is_prescription_query("Ee report lo actual ga problem enti? Naaku simple ga explain cheyyi."))
        self.assertTrue(is_prescription_query("Ee tablet enduku use chestaru?"))
        self.assertTrue(is_prescription_query("Read my prescription"))
        self.assertTrue(is_prescription_query("ఈ మందులు ఎందుకు వాడతారు?"))

    def test_report_panel_detection(self) -> None:
        hba1c_doc = _make_doc(
            "d1",
            "diabetes.pdf",
            "HbA1c 7.4 % Fasting Glucose 148 mg/dL",
            [LabTestResult(test_name="HbA1c", observed_value="7.4", unit="%", reference_range="< 5.7", page_number=1)],
        )
        panels, notes = detect_report_panels(hba1c_doc)
        self.assertIn("diabetes_hba1c", panels)
        self.assertTrue(any("HbA1c" in n for n in notes))

        cbc_lipid_doc = _make_doc(
            "d2",
            "cbc_lipid.pdf",
            "Hemoglobin 11.2 g/dL Platelets 220 Total Cholesterol 235 LDL 160 HDL 38 Triglycerides 190",
            [],
        )
        panels2, _ = detect_report_panels(cbc_lipid_doc)
        self.assertIn("cbc", panels2)
        self.assertIn("lipid_profile", panels2)

        thyroid_doc = _make_doc(
            "d3",
            "thyroid.pdf",
            "TSH 6.8 uIU/mL Free T4 0.9 ng/dL",
            [],
        )
        panels3, _ = detect_report_panels(thyroid_doc)
        self.assertIn("thyroid_profile", panels3)

        ecg_doc = _make_doc(
            "d4",
            "ecg.pdf",
            "ECG: Normal sinus rhythm, Heart Rate 82 bpm, PR interval 160 ms, QRS 88 ms, QTc 410 ms",
            [],
        )
        panels4, ecg_notes = detect_report_panels(ecg_doc)
        self.assertIn("ecg", panels4)
        self.assertTrue(any("ECG" in n for n in ecg_notes))

    def test_system_instruction_includes_pediatric_and_intent_guidance(self) -> None:
        sym_instr = build_system_instruction("en", has_rag_context=True, intent="symptom_guidance")
        self.assertIn("Symptom Understanding & Guidance", sym_instr)
        self.assertIn("parent or guardian", sym_instr)

        cx_instr = build_system_instruction("te_en", has_rag_context=False, intent="complex_disease")
        self.assertIn("Complex Disease Education", cx_instr)
        self.assertIn("Teluglish", cx_instr)


class TestUniversalMedicalDocumentAsk(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        app.dependency_overrides[require_authenticated_user] = lambda: AuthenticatedUser(
            user_id="user-1",
            email="test@example.com",
            access_token="tok",
        )

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    @patch("app.api.documents.genai.Client")
    @patch("app.api.documents.retrieve_medical_knowledge")
    @patch("app.api.documents.list_user_documents")
    @patch("app.api.documents.get_saved_prescription")
    @patch("app.api.documents.get_user_document")
    @patch("app.api.documents.get_user_supabase_client")
    @patch("app.api.documents.extract_prescription_from_document")
    def test_hba1c_teluglish_report_analysis_and_historical_comparison(
        self,
        mock_rx_extract: MagicMock,
        mock_supa: MagicMock,
        mock_get_doc: MagicMock,
        mock_get_rx: MagicMock,
        mock_list_docs: MagicMock,
        mock_rag: MagicMock,
        mock_genai: MagicMock,
    ) -> None:
        mock_supa.return_value = MagicMock()
        mock_get_rx.return_value = None
        mock_rag.return_value = ([], [])

        current_doc = _make_doc(
            "doc-curr",
            "hba1c_dec.pdf",
            "HbA1c: 7.4 % (Ref: < 5.7 %)\nFasting Glucose: 148 mg/dL (Ref: 70 - 99 mg/dL)",
            [
                LabTestResult(test_name="HbA1c", observed_value="7.4", unit="%", reference_range="< 5.7", page_number=1),
                LabTestResult(test_name="Fasting Glucose", observed_value="148", unit="mg/dL", reference_range="70 - 99", page_number=1),
            ],
            report_date="2026-12-01",
        )
        prev_doc = _make_doc(
            "doc-prev",
            "hba1c_jun.pdf",
            "HbA1c: 6.5 % (Ref: < 5.7 %)",
            [
                LabTestResult(test_name="HbA1c", observed_value="6.5", unit="%", reference_range="< 5.7", page_number=1),
            ],
            report_date="2026-06-01",
        )
        mock_get_doc.return_value = current_doc
        mock_list_docs.return_value = [current_doc, prev_doc]

        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = MagicMock(
            text="Ee report lo HbA1c 7.4% (normal <5.7%) mariyu Fasting Glucose 148 mg/dL (70-99) konchem ekkuvaga unnayi."
        )
        mock_genai.return_value = mock_client

        resp = self.client.post(
            "/documents/doc-curr/ask",
            json={
                "question": "Ee report lo actual ga problem enti? Naaku simple ga explain cheyyi.",
                "language": "auto",
                "history": [
                    {"role": "user", "content": "I uploaded my diabetes report."},
                    {"role": "assistant", "content": "I have your report ready. What would you like to know?"},
                ],
            },
        )
        self.assertEqual(resp.status_code, 200)
        mock_rx_extract.assert_not_called()

        prompt_sent = mock_client.models.generate_content.call_args.kwargs["contents"]
        self.assertIn("diabetes_hba1c", prompt_sent)
        self.assertIn("above_reference_range", prompt_sent)
        self.assertIn("previous=6.5", prompt_sent)
        self.assertIn("current=7.4", prompt_sent)
        self.assertIn("recent_conversation_context", prompt_sent)
        sys_instr = mock_client.models.generate_content.call_args.kwargs["config"].system_instruction
        self.assertIn("Teluglish", sys_instr)

    @patch("app.api.documents.get_user_document")
    @patch("app.api.documents.get_user_supabase_client")
    def test_unreadable_report_returns_422(
        self, mock_supa: MagicMock, mock_get_doc: MagicMock
    ) -> None:
        mock_supa.return_value = MagicMock()
        mock_get_doc.return_value = _make_doc("doc-empty", "blank.pdf", "   ", [])
        resp = self.client.post(
            "/documents/doc-empty/ask",
            json={"question": "Explain this report"},
        )
        self.assertEqual(resp.status_code, 422)


if __name__ == "__main__":
    unittest.main()
