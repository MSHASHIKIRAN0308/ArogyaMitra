import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, require_authenticated_user
from app.main import app
from app.rag.retriever import _is_chunk_topically_relevant
from app.schemas.memory import HealthMemoryItem, HealthMemorySettings
from app.services.gemini_service import build_system_instruction
from app.services.medical_intent import classify_medical_intent
from app.services.memory_repository import select_relevant_memories
from app.services.symptom_analyzer import (
    analyze_symptom_context,
    format_symptom_context_for_prompt,
)


class TestStage5B1SymptomIntelligence(unittest.TestCase):
    def test_distinct_symptoms_produce_distinct_structured_contexts(self) -> None:
        prompts = [
            "I have a headache since morning",
            "I have a fever",
            "I have body pain",
            "I have vomiting",
            "I have loose motions",
            "I have stomach pain",
            "I have a cough",
            "I have difficulty sleeping",
        ]
        primaries = set()
        notes = set()
        for q in prompts:
            ctx = analyze_symptom_context(q)
            self.assertIsNotNone(ctx.primary_symptom, f"Missing symptom for: {q}")
            primaries.add(ctx.primary_symptom)
            notes.add(format_symptom_context_for_prompt(ctx))

        self.assertEqual(len(primaries), len(prompts))
        self.assertEqual(len(notes), len(prompts))

    def test_misspellings_and_emergency_escalation(self) -> None:
        self.assertEqual(analyze_symptom_context("I have a bad headche").primary_symptom, "headache")
        self.assertEqual(analyze_symptom_context("fevr since yesterday").primary_symptom, "fever")
        self.assertEqual(analyze_symptom_context("vomitting and diarhea").primary_symptom, "vomiting")
        self.assertIn("diarrhoea", analyze_symptom_context("vomitting and diarhea").associated_symptoms)
        self.assertEqual(classify_medical_intent("I have chest pain and shortness of breath"), "emergency")
        self.assertEqual(classify_medical_intent("diabetis info please"), "chronic_disease")
        self.assertEqual(classify_medical_intent("thyriod symptoms"), "chronic_disease")

    def test_rag_topical_relevance_filter_drops_unrelated_chunks(self) -> None:
        self.assertFalse(
            _is_chunk_topically_relevant(
                query="I have a headache since morning",
                title="Diabetes and Blood Sugar Control",
                content="Insulin regulates blood glucose levels in type 2 diabetes.",
                similarity=0.61,
            )
        )
        self.assertTrue(
            _is_chunk_topically_relevant(
                query="I have a headache since morning",
                title="Tension Headache Overview",
                content="Tension headache causes dull pressure around the forehead.",
                similarity=0.61,
            )
        )
        # High semantic similarity still allowed
        self.assertTrue(
            _is_chunk_topically_relevant(
                query="I have a headache",
                title="Cephalgia Clinical Overview",
                content="Cranial pain evaluation.",
                similarity=0.78,
            )
        )

    def test_symptom_instruction_does_not_auto_recommend_otc_drugs(self) -> None:
        sym_ctx = format_symptom_context_for_prompt(analyze_symptom_context("I have a headache"))
        instr = build_system_instruction(
            "en", has_rag_context=False, intent="symptom_guidance", symptom_context_note=sym_ctx
        )
        self.assertIn("Do NOT automatically recommend paracetamol", instr)
        self.assertIn("headache", instr.lower())


class TestStage5CPersonalHealthMemory(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        app.dependency_overrides.clear()

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_memory_endpoints_require_authentication(self) -> None:
        self.assertEqual(self.client.get("/memory").status_code, 401)
        self.assertEqual(self.client.get("/memory/settings").status_code, 401)
        self.assertEqual(
            self.client.post("/memory", json={"memory_key": "Diabetes", "memory_value": "Type 2"}).status_code,
            401,
        )

    @patch("app.api.memory.get_user_supabase_client")
    @patch("app.services.memory_repository.get_memory_settings")
    def test_saving_memory_blocked_without_consent(
        self, mock_settings: MagicMock, mock_supa: MagicMock
    ) -> None:
        app.dependency_overrides[require_authenticated_user] = lambda: AuthenticatedUser(
            user_id="user-a", email="a@example.com", access_token="tok-a"
        )
        mock_supa.return_value = MagicMock()
        mock_settings.return_value = HealthMemorySettings(consent_given=False, memory_enabled=False)

        resp = self.client.post(
            "/memory",
            json={
                "category": "condition",
                "memory_key": "Diabetes",
                "memory_value": "Type 2 diabetes",
                "confirmed_by_user": True,
            },
        )
        self.assertEqual(resp.status_code, 403)

    def test_select_relevant_memories_filters_expired_and_unconfirmed(self) -> None:
        now = datetime.now(timezone.utc)
        past = (now - timedelta(days=5)).isoformat()
        future = (now + timedelta(days=30)).isoformat()
        items = [
            HealthMemoryItem(
                id="m1", user_id="u1", category="condition",
                memory_key="Diabetes", memory_value="Type 2 diabetes",
                confirmed_by_user=True, is_active=True, expires_at=future,
                created_at=now.isoformat(), updated_at=now.isoformat(),
            ),
            HealthMemoryItem(
                id="m2", user_id="u1", category="condition",
                memory_key="Expired note", memory_value="Old diabetes reading",
                confirmed_by_user=True, is_active=True, expires_at=past,
                created_at=now.isoformat(), updated_at=now.isoformat(),
            ),
            HealthMemoryItem(
                id="m3", user_id="u1", category="condition",
                memory_key="AI guess", memory_value="Possible diabetes",
                source_type="ai_summary", confirmed_by_user=False, is_active=True,
                created_at=now.isoformat(), updated_at=now.isoformat(),
            ),
        ]
        selected = select_relevant_memories(items, "What does my latest blood report mean?")
        self.assertEqual([m.id for m in selected], ["m1"])

    @patch("app.api.memory.get_user_supabase_client")
    def test_user_a_cannot_access_user_b_memory_on_update_or_delete(
        self, mock_supa: MagicMock
    ) -> None:
        # Simulate RLS / user_id filter returning empty list when User A targets User B's memory ID
        mock_client = MagicMock()
        mock_table = MagicMock()
        mock_table.update.return_value.eq.return_value.eq.return_value.execute.return_value = MagicMock(data=[])
        mock_table.delete.return_value.eq.return_value.eq.return_value.execute.return_value = MagicMock(data=[])
        mock_client.table.return_value = mock_table
        mock_supa.return_value = mock_client

        app.dependency_overrides[require_authenticated_user] = lambda: AuthenticatedUser(
            user_id="user-a", email="a@example.com", access_token="tok-a"
        )
        r_patch = self.client.patch("/memory/user-b-mem-id", json={"memory_value": "hacked"})
        r_del = self.client.delete("/memory/user-b-mem-id")
        self.assertEqual(r_patch.status_code, 404)
        self.assertEqual(r_del.status_code, 404)


if __name__ == "__main__":
    unittest.main()
