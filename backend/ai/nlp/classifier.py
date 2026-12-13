"""
CropPulse – NLP Farmer Query Intent Classifier Service
Runs sub-10ms intent inference using TF-IDF + Logistic Regression and applies
confidence & ambiguity safeguards before routing farmer questions.
"""

import time
from typing import Dict, Any, Optional
from loguru import logger

from ai_models.nlp_intent.preprocess import (
    INTENT_DISPLAY_NAMES,
    preprocess_farmer_query,
)
from backend.ai.nlp.model_manager import intent_model_manager


class IntentClassificationError(Exception):
    """Base error for NLP query classification."""
    pass


class IntentModelNotAvailableError(IntentClassificationError):
    """Raised when the trained intent classifier artifact is missing."""
    pass


class IntentClassifierService:
    """Fast, interpretable intent classifier for agricultural farmer queries."""

    def __init__(self, manager=intent_model_manager):
        self.manager = manager

    def classify(
        self,
        query: str,
        confidence_threshold: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Classify a farmer query into one of 5 agricultural intents.

        Raises:
            ValueError: If query text is blank or contains no usable tokens.
            IntentModelNotAvailableError: If intent_classifier.pkl is not available.
        """
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query text must be a non-empty string.")

        cleaned = preprocess_farmer_query(query)
        if not cleaned:
            raise ValueError(
                "Query does not contain recognizable words. Please describe your crop question in English."
            )

        pipeline = self.manager.get_pipeline()
        if pipeline is None:
            logger.warning("NLP classification requested but intent classifier is not loaded.")
            raise IntentModelNotAvailableError(
                "NLP intent classifier is not available. "
                "Run 'python ai_models/nlp_intent/train_intent.py' to generate intent_classifier.pkl."
            )

        t0 = time.perf_counter()
        probs = pipeline.predict_proba([query])[0]
        inference_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        classes = list(pipeline.named_steps["clf"].classes_)
        scores = {str(cls): round(float(p), 4) for cls, p in zip(classes, probs)}
        sorted_items = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)

        top_intent, top_conf = sorted_items[0]
        second_intent, second_conf = sorted_items[1] if len(sorted_items) > 1 else (top_intent, 0.0)
        threshold = (
            float(confidence_threshold)
            if confidence_threshold is not None
            else float(self.manager.confidence_threshold)
        )

        is_low_confidence = top_conf < threshold
        effective_intent = "general_agricultural_information" if is_low_confidence else top_intent

        return {
            "query": query.strip(),
            "normalized_tokens": cleaned.split(),
            "intent": effective_intent,
            "raw_top_intent": top_intent,
            "intent_display": INTENT_DISPLAY_NAMES.get(effective_intent, effective_intent),
            "confidence": round(float(top_conf), 4),
            "confidence_margin": round(float(top_conf - second_conf), 4),
            "secondary_intent": second_intent,
            "is_low_confidence": is_low_confidence,
            "fallback_applied": is_low_confidence and effective_intent != top_intent,
            "all_scores": dict(sorted_items),
            "inference_ms": inference_ms,
            "model_version": self.manager.version,
        }


intent_classifier = IntentClassifierService()
