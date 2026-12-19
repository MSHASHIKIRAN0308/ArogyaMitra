import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, require_authenticated_user
from app.main import app
from app.schemas.documents import DocumentRecord, ExtractedPage, StructuredReportData
from app.schemas.prescription import (
    ConfidenceLevel,
    DocumentType,
    MedicineInformationResponse,
    PrescriptionData,
    PrescriptionExtractionResponse,
    PrescriptionMedicineItem,
)
from app.services.indian_medicine_catalog import resolve_medicine_identity
from app.services.medical_intent import is_prescription_query
from app.services.medicine_information import (
    _VERIFIED_LOOKUP_CACHE,
    clear_medicine_lookup_cache,
    lookup_medicine_information,
)


def _rx_doc(doc_id: str = "rx-1") -> DocumentRecord:
    return DocumentRecord(
        document_id=doc_id,
        user_id="user-1",
        file_name="prescription.jpg",
        file_type="image/jpeg",
        file_size_bytes=4096,
        storage_path=f"user-1/{doc_id}.jpg",
        processing_status="completed",
        page_count=1,
        pages=[ExtractedPage(page_number=1, text="Tab Dolo 650 OD\nTab Pan-D 1-0-0", extraction_method="ocr")],
        structured_data=StructuredReportData(),
        created_at="2026-12-19T00:00:00Z",
    )


class TestMedicineIdentityResolution(unittest.TestCase):
    def setUp(self) -> None:
        clear_medicine_lookup_cache()

    def test_indian_brand_and_generic_verification(self) -> None:
        # Known Indian brand with dosage form & strength
        dolo = lookup_medicine_information("Tab. Dolo 650mg", language="en")
        self.assertTrue(dolo.found)
        self.assertEqual(dolo.verification_status, "verified")
        self.assertEqual(dolo.verified_generic_name, "Paracetamol (Acetaminophen)")
        self.assertIn("fever", (dolo.approved_uses or "").lower())
        self.assertTrue(bool(dolo.how_it_works))
        self.assertTrue(bool(dolo.source_name))

        # Generic medicine name
        met = lookup_medicine_information("Metformin 500mg", language="en")
        self.assertTrue(met.found)
        self.assertEqual(met.verification_status, "verified")
        self.assertEqual(met.active_ingredients, ["Metformin"])

        # Indian brand Telma 40 & Thyronorm
        telma = lookup_medicine_information("Telma 40", language="en")
        self.assertEqual(telma.verification_status, "verified")
        self.assertEqual(telma.verified_generic_name, "Telmisartan")

    def test_similar_names_stay_distinct(self) -> None:
        pan40 = lookup_medicine_information("Pan 40", language="en")
        pan_d = lookup_medicine_information("Pan-D", language="en")
        self.assertEqual(pan40.active_ingredients, ["Pantoprazole"])
        self.assertEqual(pan_d.active_ingredients, ["Pantoprazole", "Domperidone"])

    def test_multi_ingredient_formulations(self) -> None:
        aug = lookup_medicine_information("Augmentin 625 Duo", language="en")
        self.assertEqual(aug.verification_status, "verified")
        self.assertEqual(aug.active_ingredients, ["Amoxicillin", "Clavulanic Acid"])

        comb = lookup_medicine_information("Combiflam", language="en")
        self.assertEqual(comb.verification_status, "verified")
        self.assertEqual(comb.active_ingredients, ["Ibuprofen", "Paracetamol"])

    def test_uncertain_and_unknown_ocr_names_never_invent_uses(self) -> None:
        # User-reported unreadable OCR examples
        for bad_name in ("Zonon Plus", "Qube 200mg", "Ari ven", "River! Osrs", "Xyzqvbn 999mg"):
            with patch("app.services.medicine_information.httpx.Client") as mock_http:
                mock_http.return_value.__enter__.return_value.get.return_value = MagicMock(
                    status_code=404, json=lambda: {}
                )
                res = lookup_medicine_information(bad_name, language="en")
                self.assertFalse(res.found, f"Should not invent identity for {bad_name}")
                self.assertIn(res.verification_status, ("possible_match", "unable_to_identify"))
                self.assertNotIn("prescribed for specific clinical conditions", res.localized_summary.lower())

        # Strength alone is never sufficient
        parsed, status, entry, cands, _ = resolve_medicine_identity("200mg")
        self.assertEqual(status, "unable_to_identify")
        self.assertIsNone(entry)
        self.assertEqual(cands, [])

        # Failed lookups must NOT be cached
        self.assertEqual(len(_VERIFIED_LOOKUP_CACHE), 0)

    def test_fuzzy_candidate_marked_possible_match_unverified(self) -> None:
        with patch("app.services.medicine_information.httpx.Client") as mock_http:
            mock_http.return_value.__enter__.return_value.get.return_value = MagicMock(
                status_code=404, json=lambda: {}
            )
            res = lookup_medicine_information("Paracetmol", language="en")
            self.assertFalse(res.found)
            self.assertEqual(res.verification_status, "possible_match")
            self.assertGreaterEqual(len(res.candidate_matches), 1)
            self.assertIn("unverified", res.candidate_matches[0].reason.lower())

    def test_followup_routing_keywords(self) -> None:
        for q in (
            "What are these tablets used for?",
            "Explain each medicine.",
            "What are the side effects?",
            "Why did the doctor prescribe this?",
            "Explain this prescription in Telugu.",
            "Ee tablets enduku use chestaru?",
            "Prathi tablet gurinchi cheppu.",
            "Explain all tablets.",
            "What are their uses?",
        ):
            self.assertTrue(is_prescription_query(q), f"Missed follow-up query: {q}")


class TestPrescriptionFollowupAndCorrection(unittest.TestCase):
    def setUp(self) -> None:
        clear_medicine_lookup_cache()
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
    @patch("app.api.documents.save_prescription")
    @patch("app.api.documents.get_saved_prescription")
    @patch("app.api.documents.get_user_document")
    @patch("app.api.documents.get_user_supabase_client")
    @patch("app.api.documents.extract_prescription_from_document")
    def test_followup_reuses_saved_rx_retries_failed_lookup_without_ocr(
        self,
        mock_ocr_extract: MagicMock,
        mock_supa: MagicMock,
        mock_get_doc: MagicMock,
        mock_get_rx: MagicMock,
        mock_save_rx: MagicMock,
        mock_rag: MagicMock,
        mock_genai: MagicMock,
    ) -> None:
        mock_supa.return_value = MagicMock()
        mock_get_doc.return_value = _rx_doc()
        mock_rag.return_value = ([], [])

        # Simulate saved prescription with stale failed medicine_info (old openFDA miss)
        saved_rx = PrescriptionExtractionResponse(
            prescription=PrescriptionData(
                document_id="rx-1",
                document_type=DocumentType.PRINTED_PRESCRIPTION,
                classification_confidence=ConfidenceLevel.HIGH,
                recognition_status="recognized",
                medicines=[
                    PrescriptionMedicineItem(
                        medicine_name_as_written="Dolo 650",
                        strength="650 mg",
                        frequency="SOS",
                        extraction_confidence=ConfidenceLevel.HIGH,
                    ),
                    PrescriptionMedicineItem(
                        medicine_name_as_written="Ari ven",
                        extraction_confidence=ConfidenceLevel.LOW,
                    ),
                ],
            ),
            medicine_info=[
                MedicineInformationResponse(
                    query="Dolo 650",
                    found=False,
                    verification_status="unable_to_identify",
                    localized_summary="Not found previously",
                    safety_disclaimer="General info only.",
                )
            ],
            interaction_notice="Consult doctor.",
            language="en",
            analysis_timestamp="2026-12-19T00:00:00Z",
        )
        mock_get_rx.return_value = saved_rx

        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = MagicMock(
            text="Medicine name: Dolo 650 (Paracetamol)..."
        )
        mock_genai.return_value = mock_client

        # Follow-up in English, Telugu, and Teluglish
        for q, expected_lang_snippet in [
            ("What are their uses?", "clear, simple English"),
            ("Ee tablets enduku use chestaru?", "Teluglish"),
            ("ఈ మందులు ఎందుకు వాడతారు?", "natural Telugu"),
        ]:
            resp = self.client.post("/documents/rx-1/ask", json={"question": q, "language": "auto"})
            self.assertEqual(resp.status_code, 200)
            # Must NOT rerun OCR!
            mock_ocr_extract.assert_not_called()
            sent_prompt = mock_client.models.generate_content.call_args.kwargs["contents"]
            sent_sys = mock_client.models.generate_content.call_args.kwargs["config"].system_instruction
            self.assertIn("VERIFIED IDENTITY for 'Dolo 650'", sent_prompt)
            self.assertIn("Paracetamol (Acetaminophen)", sent_prompt)
            self.assertIn("UNABLE TO IDENTIFY for 'Ari ven'", sent_prompt)
            self.assertIn(expected_lang_snippet, sent_sys)

    @patch("app.api.documents.save_prescription")
    @patch("app.api.documents.get_saved_prescription")
    @patch("app.api.documents.get_user_supabase_client")
    def test_corrected_ocr_name_triggers_fresh_verified_lookup(
        self,
        mock_supa: MagicMock,
        mock_get_rx: MagicMock,
        mock_save_rx: MagicMock,
    ) -> None:
        mock_supa.return_value = MagicMock()
        mock_get_rx.return_value = PrescriptionExtractionResponse(
            prescription=PrescriptionData(
                document_id="rx-1",
                document_type=DocumentType.HANDWRITTEN_PRESCRIPTION,
                medicines=[
                    PrescriptionMedicineItem(
                        medicine_name_as_written="Ari ven",
                        extraction_confidence=ConfidenceLevel.LOW,
                    )
                ],
            ),
            medicine_info=[],
            interaction_notice="Consult doctor.",
            language="en",
            analysis_timestamp="2026-12-19T00:00:00Z",
        )

        resp = self.client.post(
            "/documents/rx-1/prescription/correct",
            json={
                "language": "en",
                "corrections": [{"index": 0, "corrected_medicine_name": "Azithral 500"}],
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["medicine_info"][0]["verification_status"], "verified")
        self.assertEqual(data["medicine_info"][0]["verified_generic_name"], "Azithromycin")
        self.assertEqual(data["medicine_info"][0]["original_extracted_name"], "Ari ven")


if __name__ == "__main__":
    unittest.main()
