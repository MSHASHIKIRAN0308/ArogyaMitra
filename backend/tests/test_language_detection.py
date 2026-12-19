import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, require_authenticated_user
from app.main import app
from app.schemas.documents import DocumentRecord, ExtractedPage, LabTestResult, StructuredReportData
from app.schemas.prescription import (
    ConfidenceLevel,
    PrescriptionData,
    PrescriptionExtractionResponse,
    PrescriptionMedicineItem,
)
from app.services.gemini_service import build_system_instruction
from app.services.language_detector import detect_message_language


class TestLanguageDetector(unittest.TestCase):
    def test_english_detection(self) -> None:
        res = detect_message_language("What is diabetes and how is HbA1c measured?")
        self.assertEqual(res.language, "en")
        self.assertEqual(res.db_language, "en")

    def test_telugu_script_detection(self) -> None:
        res = detect_message_language("మధుమేహం అంటే ఏమిటి?")
        self.assertEqual(res.language, "te")
        self.assertEqual(res.db_language, "te")

    def test_teluglish_detection(self) -> None:
        res = detect_message_language("Diabetes ante enti? Naku konchem explain cheyandi.")
        self.assertEqual(res.language, "te_en")
        self.assertEqual(res.db_language, "en")

    def test_ambiguous_short_messages(self) -> None:
        for msg in ("ok", "hi", "yes", "?", "hmm"):
            res = detect_message_language(msg)
            self.assertEqual(res.language, "auto", f"Failed for {msg}")
            self.assertEqual(res.db_language, "en")

    def test_system_instruction_no_duplicate_translations(self) -> None:
        en_instr = build_system_instruction("en", has_rag_context=True)
        te_instr = build_system_instruction("te", has_rag_context=True)
        te_en_instr = build_system_instruction("te_en", has_rag_context=True)
        auto_instr = build_system_instruction("auto", has_rag_context=False)

        self.assertIn("Respond entirely in clear, friendly, easy-to-understand English", en_instr)
        self.assertIn("Respond entirely in clear, natural Telugu script", te_instr)
        self.assertIn("Telugu-English mixed style", te_en_instr)
        self.assertIn("Automatically match the exact language", auto_instr)


class TestAutomaticLanguageSequences(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        app.dependency_overrides.clear()

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    @patch("app.api.chat.retrieve_medical_knowledge")
    @patch("app.api.chat.generate_chat_reply")
    def test_sequences_1_to_6_and_9_chat(
        self, mock_gemini: MagicMock, mock_rag: MagicMock
    ) -> None:
        mock_rag.return_value = ([], [])

        def fake_gemini(message, history, language, retrieved_chunks=None, intent="general_health", **_kwargs):
            if language == "te":
                return ("మధుమేహం అంటే రక్తంలో చక్కెర స్థాయి ఎక్కువగా ఉండటం.", "gemini-test")
            if language == "te_en":
                return ("Diabetes ante blood lo sugar levels ekkuvaga undadam.", "gemini-test")
            if language == "auto":
                return ("Hello! How can I help with your health question today?", "gemini-test")
            return ("Diabetes is a condition where blood glucose levels are elevated.", "gemini-test")

        mock_gemini.side_effect = fake_gemini

        # Sequence 1: English -> English
        r1 = self.client.post("/chat", json={"message": "What is diabetes?", "language": "auto"})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(mock_gemini.call_args.kwargs["language"], "en")
        self.assertIn("blood glucose", r1.json()["response"])

        # Sequence 2: Telugu script -> Telugu
        r2 = self.client.post("/chat", json={"message": "మధుమేహం అంటే ఏమిటి?", "language": "auto"})
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(mock_gemini.call_args.kwargs["language"], "te")
        self.assertIn("మధుమేహం", r2.json()["response"])

        # Sequence 3: Teluglish -> Telugu-English
        r3 = self.client.post("/chat", json={"message": "Diabetes ante enti?", "language": "auto"})
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(mock_gemini.call_args.kwargs["language"], "te_en")
        self.assertIn("Diabetes ante", r3.json()["response"])

        # Sequence 4: English conversation followed by Telugu
        r4 = self.client.post(
            "/chat",
            json={
                "message": "రక్తపోటు అంటే ఏమిటి?",
                "history": [
                    {"role": "user", "content": "What is diabetes?"},
                    {"role": "assistant", "content": "Diabetes is elevated blood sugar."},
                ],
            },
        )
        self.assertEqual(r4.status_code, 200)
        self.assertEqual(mock_gemini.call_args.kwargs["language"], "te")

        # Sequence 5: Telugu conversation followed by English
        r5 = self.client.post(
            "/chat",
            json={
                "message": "What are normal HbA1c levels?",
                "history": [
                    {"role": "user", "content": "మధుమేహం అంటే ఏమిటి?"},
                    {"role": "assistant", "content": "మధుమేహం అంటే..."},
                ],
            },
        )
        self.assertEqual(r5.status_code, 200)
        self.assertEqual(mock_gemini.call_args.kwargs["language"], "en")

        # Sequence 6: Alternating English and Telugu messages
        for msg, expected_lang in [
            ("Explain thyroid test", "en"),
            ("థైరాయిడ్ పరీక్ష ఎందుకు చేస్తారు?", "te"),
            ("Thank you, what about TSH?", "en"),
            ("ధన్యవాదాలు, TSH నార్మల్ ఎంత?", "te"),
        ]:
            resp = self.client.post("/chat", json={"message": msg})
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(mock_gemini.call_args.kwargs["language"], expected_lang)

        # Sequence 9: Ambiguous short messages
        r9 = self.client.post("/chat", json={"message": "ok"})
        self.assertEqual(r9.status_code, 200)
        self.assertEqual(mock_gemini.call_args.kwargs["language"], "auto")

    @patch("app.api.documents.genai.Client")
    @patch("app.api.documents.retrieve_medical_knowledge")
    @patch("app.api.documents.get_saved_prescription")
    @patch("app.api.documents.get_user_document")
    @patch("app.api.documents.get_user_supabase_client")
    def test_sequences_7_and_8_document_followups(
        self,
        mock_supa_client: MagicMock,
        mock_get_doc: MagicMock,
        mock_get_rx: MagicMock,
        mock_rag: MagicMock,
        mock_gemini_client: MagicMock,
    ) -> None:
        app.dependency_overrides[require_authenticated_user] = lambda: AuthenticatedUser(
            user_id="user-1",
            email="test@example.com",
            access_token="tok",
        )
        mock_supa_client.return_value = MagicMock()
        mock_rag.return_value = ([], [])
        mock_get_doc.return_value = DocumentRecord(
            document_id="doc-1",
            user_id="user-1",
            file_name="report.pdf",
            file_type="pdf",
            file_size_bytes=1024,
            storage_path="user-1/doc-1.pdf",
            processing_status="completed",
            page_count=1,
            pages=[ExtractedPage(page_number=1, text="HbA1c: 6.8 % (Ref: < 5.7 %)", extraction_method="pdf_text")],
            structured_data=StructuredReportData(
                lab_results=[LabTestResult(test_name="HbA1c", observed_value="6.8", unit="%", reference_range="< 5.7%", page_number=1)]
            ),
            created_at="2026-01-01T00:00:00Z",
        )

        # Sequence 7: Medical report follow-up in Telugu
        mock_get_rx.return_value = None
        mock_gemini_instance = MagicMock()
        mock_gemini_instance.models.generate_content.return_value = MagicMock(
            text="మీ రిపోర్టులో HbA1c విలువ 6.8% గా ఉంది."
        )
        mock_gemini_client.return_value = mock_gemini_instance

        r7 = self.client.post(
            "/documents/doc-1/ask",
            json={"question": "నా HbA1c రిపోర్ట్ వివరించండి", "language": "auto"},
        )
        self.assertEqual(r7.status_code, 200)
        call_kwargs = mock_gemini_instance.models.generate_content.call_args.kwargs
        self.assertIn("Respond ONLY in clear, natural Telugu", call_kwargs["config"].system_instruction)

        # Sequence 8: Prescription follow-up in English
        mock_get_rx.return_value = PrescriptionExtractionResponse(
            prescription=PrescriptionData(
                document_id="doc-1",
                medicines=[
                    PrescriptionMedicineItem(
                        medicine_name_as_written="Metformin 500mg",
                        generic_name="Metformin",
                        strength="500 mg",
                        frequency="Twice daily",
                        extraction_confidence=ConfidenceLevel.HIGH,
                    )
                ],
            ),
            interaction_notice="Consult your doctor or pharmacist.",
            language="en",
            analysis_timestamp="2026-01-01T00:00:00Z",
        )
        mock_gemini_instance.models.generate_content.return_value = MagicMock(
            text="Your prescription explained: Metformin 500 mg..."
        )
        r8 = self.client.post(
            "/documents/doc-1/ask",
            json={"question": "Why are these tablets used?", "language": "auto"},
        )
        self.assertEqual(r8.status_code, 200)
        call_kwargs_en = mock_gemini_instance.models.generate_content.call_args.kwargs
        self.assertIn("Respond ONLY in clear, simple English", call_kwargs_en["config"].system_instruction)


if __name__ == "__main__":
    unittest.main()
