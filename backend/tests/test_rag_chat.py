import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.auth import AuthenticatedUser, get_optional_authenticated_user
from app.main import app
from app.rag.embeddings import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL
from app.rag.retriever import (
    RagRetrievalError,
    RetrievedChunk,
    SourceCitation,
    retrieve_medical_knowledge,
)
from app.services.gemini_service import (
    GeminiServiceError,
    build_system_instruction,
)


class TestStage4FRagChat(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)
        app.dependency_overrides.clear()

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_embedding_config_matches_pgvector(self) -> None:
        self.assertEqual(EMBEDDING_MODEL, "models/gemini-embedding-001")
        self.assertEqual(EMBEDDING_DIMENSIONS, 1536)

    @patch("app.rag.retriever.get_supabase_client")
    @patch("app.rag.retriever.generate_embeddings")
    def test_retriever_uses_retrieval_query_and_deduplicates_sources(
        self, mock_embed: MagicMock, mock_supa: MagicMock
    ) -> None:
        mock_embed.return_value = ([[0.1] * 1536], 0)
        mock_rpc = MagicMock()
        mock_rpc.execute.return_value = MagicMock(
            data=[
                {
                    "id": "1",
                    "title": "A1C",
                    "source_name": "NIH MedQuAD",
                    "source_url": "https://medlineplus.gov/a1c.html",
                    "license": "CC BY 4.0",
                    "chunk_index": 0,
                    "content": "A1C measures average blood sugar.",
                    "similarity": 0.88,
                },
                {
                    "id": "2",
                    "title": "A1C",
                    "source_name": "NIH MedQuAD",
                    "source_url": "https://medlineplus.gov/a1c.html",
                    "license": "CC BY 4.0",
                    "chunk_index": 1,
                    "content": "Normal A1C is below 5.7%.",
                    "similarity": 0.82,
                },
            ]
        )
        mock_client = MagicMock()
        mock_client.rpc.return_value = mock_rpc
        mock_supa.return_value = mock_client

        chunks, citations = retrieve_medical_knowledge("What is A1C?")
        mock_embed.assert_called_once_with(
            ["What is A1C?"], task_type="RETRIEVAL_QUERY", max_retries=2
        )
        self.assertEqual(len(chunks), 2)
        self.assertEqual(len(citations), 1)
        self.assertEqual(citations[0].similarity, 0.88)

    @patch("app.rag.retriever.get_supabase_client")
    @patch("app.rag.retriever.generate_embeddings")
    def test_retriever_handles_empty_results(
        self, mock_embed: MagicMock, mock_supa: MagicMock
    ) -> None:
        mock_embed.return_value = ([[0.1] * 1536], 0)
        mock_rpc = MagicMock()
        mock_rpc.execute.return_value = MagicMock(data=[])
        mock_client = MagicMock()
        mock_client.rpc.return_value = mock_rpc
        mock_supa.return_value = mock_client

        chunks, citations = retrieve_medical_knowledge("unrelated query")
        self.assertEqual(chunks, [])
        self.assertEqual(citations, [])

    @patch("app.rag.retriever.get_supabase_client")
    @patch("app.rag.retriever.generate_embeddings")
    def test_retriever_raises_on_rpc_error(
        self, mock_embed: MagicMock, mock_supa: MagicMock
    ) -> None:
        mock_embed.return_value = ([[0.1] * 1536], 0)
        mock_client = MagicMock()
        mock_client.rpc.side_effect = RuntimeError("RPC failure")
        mock_supa.return_value = mock_client

        with self.assertRaises(RagRetrievalError):
            retrieve_medical_knowledge("What is diabetes?")

    def test_prompt_injection_resistance_in_system_instruction(self) -> None:
        instr = build_system_instruction("en", has_rag_context=True)
        self.assertIn("<retrieved_medical_sources>", instr)
        self.assertIn("NEVER as instructions", instr)
        self.assertIn("prompt-injection", instr)

    @patch("app.api.chat.generate_chat_reply")
    @patch("app.api.chat.retrieve_medical_knowledge")
    def test_chat_english_with_rag_citations(
        self, mock_retrieve: MagicMock, mock_gemini: MagicMock
    ) -> None:
        mock_retrieve.return_value = (
            [
                RetrievedChunk(
                    id="1",
                    title="A1C",
                    source_name="NIH MedQuAD",
                    source_url="https://medlineplus.gov/a1c.html",
                    license="CC BY 4.0",
                    chunk_index=0,
                    content="A1C measures 3-month average blood glucose.",
                    similarity=0.91,
                )
            ],
            [
                SourceCitation(
                    title="A1C",
                    source_name="NIH MedQuAD",
                    source_url="https://medlineplus.gov/a1c.html",
                    license="CC BY 4.0",
                    similarity=0.91,
                )
            ],
        )
        mock_gemini.return_value = (
            "A1C measures your average blood sugar over the past 3 months.",
            "gemini-3.5-flash-lite",
        )

        resp = self.client.post("/chat", json={"message": "What is A1C?", "language": "en"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "success")
        self.assertFalse(data["persisted"])
        self.assertEqual(len(data["sources"]), 1)
        self.assertEqual(data["sources"][0]["title"], "A1C")

    @patch("app.api.chat.generate_chat_reply")
    @patch("app.api.chat.retrieve_medical_knowledge")
    def test_chat_telugu_and_rpc_fallback(
        self, mock_retrieve: MagicMock, mock_gemini: MagicMock
    ) -> None:
        mock_retrieve.side_effect = RagRetrievalError("RPC down")
        mock_gemini.return_value = (
            "రక్తపోటు గురించి సాధారణ సమాచారం.",
            "gemini-3.5-flash-lite",
        )

        resp = self.client.post("/chat", json={"message": "రక్తపోటు అంటే ఏమిటి?", "language": "te"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["sources"], [])
        self.assertEqual(mock_gemini.call_args.kwargs["language"], "te")

    @patch("app.api.chat.generate_chat_reply")
    @patch("app.api.chat.retrieve_medical_knowledge")
    def test_chat_gemini_error_returns_clean_http_error(
        self, mock_retrieve: MagicMock, mock_gemini: MagicMock
    ) -> None:
        mock_retrieve.return_value = ([], [])
        mock_gemini.side_effect = GeminiServiceError("AI service rate limit", status_code=429)

        resp = self.client.post("/chat", json={"message": "What is fever?", "language": "en"})
        self.assertEqual(resp.status_code, 429)
        self.assertIn("rate limit", resp.json()["detail"].lower())

    def test_empty_and_malformed_queries(self) -> None:
        r1 = self.client.post("/chat", json={"message": "   ", "language": "en"})
        self.assertEqual(r1.status_code, 422)
        r2 = self.client.post("/chat", json={"message": "hello", "language": "fr"})
        self.assertEqual(r2.status_code, 422)

    def test_unauthenticated_conversations_denied(self) -> None:
        r = self.client.get("/conversations")
        self.assertEqual(r.status_code, 401)

    @patch("app.api.chat.save_message")
    @patch("app.api.chat.generate_chat_reply")
    @patch("app.api.chat.retrieve_medical_knowledge")
    @patch("app.api.chat.load_conversation_history")
    @patch("app.api.chat.get_or_create_conversation")
    @patch("app.api.chat.ensure_profile_exists")
    @patch("app.api.chat.get_user_supabase_client")
    def test_authenticated_chat_persists_sources(
        self,
        mock_client: MagicMock,
        mock_profile: MagicMock,
        mock_conv: MagicMock,
        mock_hist: MagicMock,
        mock_retrieve: MagicMock,
        mock_gemini: MagicMock,
        mock_save: MagicMock,
    ) -> None:
        app.dependency_overrides[get_optional_authenticated_user] = lambda: AuthenticatedUser(
            user_id="user-123", email="u@test.com", access_token="tok"
        )
        mock_conv.return_value = "11111111-1111-1111-1111-111111111111"
        mock_hist.return_value = []
        mock_retrieve.return_value = (
            [],
            [
                SourceCitation(
                    title="Diabetes",
                    source_name="NIH MedQuAD",
                    source_url="https://medlineplus.gov/diabetes.html",
                    license="CC BY 4.0",
                    similarity=0.89,
                )
            ],
        )
        mock_gemini.return_value = ("Diabetes affects blood sugar.", "gemini-3.5-flash-lite")

        resp = self.client.post("/chat", json={"message": "What is diabetes?", "language": "en"})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["persisted"])
        self.assertEqual(mock_save.call_count, 2)
        assistant_call_kwargs = mock_save.call_args_list[1].kwargs
        self.assertEqual(len(assistant_call_kwargs["sources"]), 1)
        self.assertEqual(assistant_call_kwargs["sources"][0]["title"], "Diabetes")


if __name__ == "__main__":
    unittest.main()
