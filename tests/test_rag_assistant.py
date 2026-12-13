"""
CropPulse – Phase 6 RAG & Grounded AI Farmer Assistant Tests
Tests document chunking, idempotent ingestion, pgvector schema contract,
SentenceTransformer semantic retrieval with relevance thresholds, Gemini RAG prompting,
extractive no-key fallback, UNCERTAIN scan safeguards, and FastAPI assistant endpoints.
"""

from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.config import settings
from backend.dependencies import get_current_user
from backend.ai.rag.embeddings import EMBEDDING_DIM, embedding_service
from backend.ai.rag.ingest import ingest_knowledge_base, load_and_chunk_corpus
from backend.ai.rag.retriever import RAGRetriever, rag_retriever
from backend.ai.rag.vector_store import (
    KnowledgeChunkORM,
    LocalKnowledgeVectorStore,
    PgVectorKnowledgeStore,
)
from backend.ai.llm.assistant import (
    FarmerAssistantService,
    LLMNotAvailableError,
    farmer_assistant,
)


class _DeterministicEmbedder:
    """Fast reproducible bag-of-words hashed unit embedder for isolated ingestion tests."""

    def embed_texts(self, texts):
        vecs = np.zeros((len(texts), EMBEDDING_DIM), dtype=np.float32)
        for i, txt in enumerate(texts):
            for tok in txt.lower().split():
                vecs[i, hash(tok) % EMBEDDING_DIM] += 1.0
            norm = np.linalg.norm(vecs[i])
            if norm > 0:
                vecs[i] /= norm
        return vecs

    def embed_query(self, query):
        return self.embed_texts([query])[0].tolist()


def test_chunk_loading_and_idempotent_local_ingestion(tmp_path):
    chunks = load_and_chunk_corpus("./knowledge_base")
    assert len(chunks) >= 10
    assert all("source_title" in c and "institution" in c and "chunk_hash" in c for c in chunks)

    idx_path = str(tmp_path / "idx.npz")
    meta_path = str(tmp_path / "chunks.json")
    embedder = _DeterministicEmbedder()

    first = ingest_knowledge_base(
        knowledge_dir="./knowledge_base",
        index_path=idx_path,
        metadata_path=meta_path,
        embedder=embedder,
        sync_pgvector=False,
    )
    assert first["local_inserted"] == len(chunks)
    assert first["local_total"] == len(chunks)

    # Second run must insert 0 duplicates (idempotency via SHA-256 chunk_hash)
    second = ingest_knowledge_base(
        knowledge_dir="./knowledge_base",
        index_path=idx_path,
        metadata_path=meta_path,
        embedder=embedder,
        sync_pgvector=False,
    )
    assert second["local_inserted"] == 0
    assert second["local_total"] == len(chunks)


def test_pgvector_orm_schema_and_unavailable_handling():
    # Confirm SQLAlchemy Vector(384) column is properly configured
    emb_col = KnowledgeChunkORM.__table__.c.embedding
    assert emb_col is not None

    bad_store = PgVectorKnowledgeStore(
        database_url="postgresql+psycopg://invalid:invalid@127.0.0.1:1/nonexistent"
    )
    assert bad_store.is_available() is False


def test_real_semantic_rag_retrieval_and_threshold_gate():
    if not embedding_service.load_model():
        pytest.skip("all-MiniLM-L6-v2 not cached offline")

    # Ensure ingested index exists
    store = LocalKnowledgeVectorStore()
    if store.count() == 0:
        ingest_knowledge_base(sync_pgvector=False)

    res = rag_retriever.retrieve("How do I prevent early blight on tomato leaves?", crop="Tomato")
    assert res["evidence_available"] is True
    assert len(res["chunks"]) >= 1
    assert len(res["citations"]) >= 1
    assert any("Early Blight" in c["content"] or "Early Blight" in c["source_title"] for c in res["chunks"])

    # Out-of-scope query or very strict threshold should mark evidence_available=False
    empty_res = rag_retriever.retrieve(
        "quantum mechanics superconductivity crystal lattice",
        min_similarity=0.55,
    )
    assert empty_res["evidence_available"] is False
    assert empty_res["chunks"] == []


@pytest.mark.parametrize(
    "query,crop,expected_intent",
    [
        ("Why are my tomato leaves getting brown rings?", "Tomato", "disease_identification"),
        ("How can I treat potato late blight safely?", "Potato", "treatment_information"),
        ("How do I prevent powdery mildew on squash?", "Squash", "disease_prevention"),
        ("How often should I water my vegetable crop?", None, "irrigation_information"),
        ("What soil pH range is suitable for blueberries?", "Blueberry", "general_agricultural_information"),
    ],
)
def test_assistant_across_all_5_intents_with_extractive_fallback(monkeypatch, query, crop, expected_intent):
    if not embedding_service.load_model():
        pytest.skip("all-MiniLM-L6-v2 not cached offline")

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    res = farmer_assistant.ask(query=query, crop_type=crop)

    assert res["intent"]["intent"] == expected_intent
    assert res["llm_used"] is False
    assert res["generation_mode"] == "grounded_extractive_fallback"
    assert res["notice"] is not None
    assert len(res["answer"]) > 50


def test_assistant_uncertain_scan_guardrail(monkeypatch):
    if not embedding_service.load_model():
        pytest.skip("all-MiniLM-L6-v2 not cached offline")

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    res = farmer_assistant.ask(
        query="What spray should I buy for my leaf?",
        crop_type="Tomato",
        disease_context={
            "prediction_status": "UNCERTAIN",
            "disease_name": "Tomato Early Blight",
            "crop_type": "Tomato",
            "confidence": 0.42,
            "explanation_available": False,
            "uncertainty_reason": "Image appears blurry.",
        },
    )
    ans_lower = res["answer"].lower()
    assert "uncertain" in ans_lower
    assert "confirmed diagnosis" in ans_lower or "sharp" in ans_lower


def test_assistant_gemini_mocked_invocation_and_strict_llm(monkeypatch, tmp_path):
    # Use local deterministic embedder + tiny temp store so test never needs network
    idx_path = str(tmp_path / "idx.npz")
    meta_path = str(tmp_path / "chunks.json")
    embedder = _DeterministicEmbedder()
    ingest_knowledge_base(
        knowledge_dir="./knowledge_base",
        index_path=idx_path,
        metadata_path=meta_path,
        embedder=embedder,
        sync_pgvector=False,
    )
    local_store = LocalKnowledgeVectorStore(index_path=idx_path, metadata_path=meta_path)
    test_retriever = RAGRetriever(embedder=embedder, vector_store=local_store)
    assistant = FarmerAssistantService(retriever=test_retriever)

    # Strict mode without key raises LLMNotAvailableError
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    with pytest.raises(LLMNotAvailableError):
        assistant.ask(query="How to prevent tomato blight?", strict_llm=True)

    # Configured key uses google-genai path
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-fake-key-for-mock")
    with patch.object(
        assistant,
        "_call_gemini",
        return_value="Based on University of Minnesota Extension guidance, mulch soil and use drip irrigation.",
    ) as mock_gemini:
        res = assistant.ask(
            query="How to prevent early blight?",
            crop_type="Tomato",
            conversation_history=[{"role": "user", "content": "Hello"}],
        )
        assert mock_gemini.called is True
        prompt_sent = mock_gemini.call_args[0][0]
        assert "DETECTED INTENT:" in prompt_sent
        assert "CONVERSATION HISTORY:" in prompt_sent
        assert res["llm_used"] is True
        assert res["generation_mode"] == "gemini_rag"
        assert res["model_name"] == settings.GEMINI_MODEL


def test_assistant_api_endpoints(monkeypatch):
    if not embedding_service.load_model():
        pytest.skip("all-MiniLM-L6-v2 not cached offline")

    with TestClient(app) as client:
        status_res = client.get("/api/v1/assistant/knowledge-status")
        assert status_res.status_code == 200
        status_data = status_res.json()
        assert status_data["indexed_chunks"] >= 1

        unauth = client.post(
            "/api/v1/assistant/chat",
            json={"query": "How do I prevent tomato blight?"},
        )
        assert unauth.status_code == 401

        async def _override_user():
            return {
                "uid": "assistant-test-user",
                "email": "farmer@croppulse.local",
                "name": "RAG Tester",
                "role": "farmer",
                "is_active": True,
            }

        app.dependency_overrides[get_current_user] = _override_user
        monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
        try:
            chat_res = client.post(
                "/api/v1/assistant/chat",
                json={
                    "query": "How can I prevent early blight on my tomatoes?",
                    "crop_type": "Tomato",
                    "conversation_history": [
                        {"role": "user", "content": "My tomato crop grew well last month."}
                    ],
                },
            )
            assert chat_res.status_code == 200
            payload = chat_res.json()
            assert payload["success"] is True
            assert payload["evidence_available"] is True
            assert len(payload["citations"]) >= 1
            assert payload["intent"]["intent"] == "disease_prevention"

            strict_res = client.post(
                "/api/v1/assistant/chat",
                json={"query": "How to treat blight?", "strict_llm": True},
            )
            assert strict_res.status_code == 503
        finally:
            app.dependency_overrides.clear()


def test_assistant_simple_greeting_friendly_reply():
    res = farmer_assistant.ask(query="hii")
    assert res["generation_mode"] == "greeting_helper"
    assert "Glad to help" in res["answer"]
    assert "I do not have a verified extension guide" not in res["answer"]


def test_assistant_rice_brown_spots_asks_clarifying_questions_and_retrieves_icar(tmp_path, monkeypatch):
    idx_path = str(tmp_path / "idx.npz")
    meta_path = str(tmp_path / "chunks.json")
    embedder = _DeterministicEmbedder()
    ingest_knowledge_base(
        knowledge_dir="./knowledge_base",
        index_path=idx_path,
        metadata_path=meta_path,
        embedder=embedder,
        sync_pgvector=False,
    )
    local_store = LocalKnowledgeVectorStore(index_path=idx_path, metadata_path=meta_path)
    test_retriever = RAGRetriever(embedder=embedder, vector_store=local_store)
    assistant = FarmerAssistantService(retriever=test_retriever)

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    res = assistant.ask(
        query="My rice leaves have brown spots. What should I do?",
        crop_type="Paddy",
    )
    ans_lower = res["answer"].lower()
    assert "when did you first notice" in ans_lower
    assert "spreading" in ans_lower
    assert "growth stage" in ans_lower


def test_rag_tfidf_fallback_under_low_memory_render_mode(monkeypatch):
    from backend.ai.rag.embeddings import EmbeddingModelNotAvailableError

    class _UnavailableEmbedder:
        def embed_query(self, query):
            raise EmbeddingModelNotAvailableError("Render low-memory skip")

    fallback_retriever = RAGRetriever(
        embedder=_UnavailableEmbedder(),
        vector_store=LocalKnowledgeVectorStore(),
    )
    svc = FarmerAssistantService(retriever=fallback_retriever)

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    res = svc.ask(query="What safe steps control powdery mildew?")
    assert res["evidence_available"] is True
    assert res["storage_backend"] == "local_tfidf_fallback"
    assert len(res["citations"]) >= 1
    assert "mildew" in res["answer"].lower()


def test_render_mode_skips_pgvector_probe(monkeypatch):
    from backend.ai.rag.vector_store import select_active_vector_store

    monkeypatch.setenv("RENDER", "true")
    monkeypatch.delenv("FORCE_TRANSFORMER_EMBEDDINGS", raising=False)
    monkeypatch.setattr(settings, "APP_ENV", "production")

    store = select_active_vector_store(prefer_pgvector=True)
    assert isinstance(store, LocalKnowledgeVectorStore)
