"""
CropPulse – Phase 5 NLP Farmer Query Intent Classifier Tests
Tests text preprocessing, cue-word preservation, missing-model safety, real TF-IDF +
Logistic Regression intent classification, low-confidence fallback, and FastAPI endpoints.
"""

import pytest
from fastapi.testclient import TestClient

from ai_models.nlp_intent.preprocess import (
    INTENT_LABELS,
    preprocess_farmer_query,
)
from ai_models.nlp_intent.evaluate_intent import evaluate_intent_model
from backend.main import app
from backend.dependencies import get_current_user
from backend.ai.nlp.model_manager import IntentModelManager, intent_model_manager
from backend.ai.nlp.classifier import IntentClassifierService, IntentModelNotAvailableError


def test_preprocess_preserves_interrogatives_and_action_cues():
    cleaned = preprocess_farmer_query("How can I prevent blight and water my tomatoes?")
    tokens = cleaned.split()
    assert "how" in tokens
    assert "prevent" in tokens
    assert "water" in tokens
    assert preprocess_farmer_query("") == ""
    assert preprocess_farmer_query("   ??? !!! ") == ""


def test_missing_nlp_model_raises_safely(tmp_path, monkeypatch):
    mgr = IntentModelManager()
    monkeypatch.setattr(mgr, "model_path", str(tmp_path / "missing_intent.pkl"))
    monkeypatch.setattr(mgr, "is_loaded", False)
    monkeypatch.setattr(mgr, "pipeline", None)
    monkeypatch.setattr(mgr, "artifact", None)

    assert mgr.load_model() is False
    svc = IntentClassifierService(manager=mgr)
    with pytest.raises(IntentModelNotAvailableError):
        svc.classify("How often should I water my tomato crop?")


@pytest.mark.parametrize(
    "query,expected_intent",
    [
        ("Why are my tomato leaves turning yellow?", "disease_identification"),
        ("How can I treat early blight on my crop?", "treatment_information"),
        ("How can I prevent crop infection next season?", "disease_prevention"),
        ("How often should I water my tomato plants?", "irrigation_information"),
        ("What is the ideal soil pH range for growing tomatoes?", "general_agricultural_information"),
    ],
)
def test_real_intent_classification_examples(query, expected_intent):
    svc = IntentClassifierService(manager=intent_model_manager)
    res = svc.classify(query)

    assert res["intent"] == expected_intent
    assert 0.0 <= res["confidence"] <= 1.0
    assert set(res["all_scores"].keys()) == set(INTENT_LABELS)
    assert res["inference_ms"] < 50.0


def test_blank_or_punctuation_query_rejected():
    svc = IntentClassifierService(manager=intent_model_manager)
    with pytest.raises(ValueError):
        svc.classify("   ")
    with pytest.raises(ValueError):
        svc.classify("12345 ??? ...")


def test_low_confidence_fallback_routes_to_general_info():
    svc = IntentClassifierService(manager=intent_model_manager)
    res = svc.classify("How often should I water my crop?", confidence_threshold=0.999)
    assert res["is_low_confidence"] is True
    assert res["intent"] == "general_agricultural_information"
    assert res["raw_top_intent"] == "irrigation_information"
    assert res["fallback_applied"] is True


def test_nlp_api_endpoints():
    with TestClient(app) as client:
        # Public /intents discovery works without auth
        intents_res = client.get("/api/v1/nlp/intents")
        assert intents_res.status_code == 200
        assert len(intents_res.json()["intents"]) == 5

        # /classify requires authentication
        unauth = client.post("/api/v1/nlp/classify", json={"query": "How to treat tomato blight?"})
        assert unauth.status_code == 401

        async def _override_user():
            return {
                "uid": "nlp-test-user",
                "email": "farmer@croppulse.local",
                "name": "NLP Tester",
                "role": "farmer",
                "is_active": True,
            }

        app.dependency_overrides[get_current_user] = _override_user
        try:
            ok_res = client.post(
                "/api/v1/nlp/classify",
                json={"query": "How can I prevent powdery mildew on squash?"},
            )
            assert ok_res.status_code == 200
            data = ok_res.json()
            assert data["success"] is True
            assert data["intent"] == "disease_prevention"

            bad_res = client.post("/api/v1/nlp/classify", json={"query": "???"})
            assert bad_res.status_code == 400
        finally:
            app.dependency_overrides.clear()


def test_evaluate_intent_script_metrics():
    report = evaluate_intent_model(
        model_path="ai_models/saved_models/intent_classifier.pkl",
        data_path="datasets/nlp/farmer_queries.csv",
        held_out_only=True,
    )
    assert report["evaluated_samples"] == 100
    assert report["accuracy"] >= 0.80
    assert report["macro_f1"] >= 0.80
