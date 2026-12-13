"""
CropPulse – Grounded AI Farmer Assistant (NLP Intent + RAG + Gemini API)
Combines Phase 5 intent classification, Phase 6 semantic retrieval (pgvector / local cosine index),
and optional leaf-disease / environmental-risk context to provide plain-language,
evidence-grounded agricultural guidance via google-genai.
"""

from typing import Any, Dict, List, Optional
from loguru import logger

from backend.config import settings
from backend.ai.nlp.classifier import intent_classifier
from backend.ai.rag.retriever import rag_retriever


SYSTEM_INSTRUCTION = """You are CropPulse, a helpful, trustworthy agricultural decision-support assistant speaking directly to a farmer.

STRICT RULES YOU MUST ALWAYS FOLLOW:
1. Language & Format: Write in very simple, warm, clear English that a farmer with basic schooling can read easily. Keep answers concise (short paragraphs + 2 to 4 clear numbered or bulleted steps). Use clean section headings without messy nested stars like "* **Title:**".
2. Clearly Separate Certainty Levels & Evidence:
   - Clearly distinguish:
     a) Confirmed scan/context vs. Possible diagnosis (never claim a model softmax score or text symptoms guarantee a disease).
     b) Guidance directly supported by "RETRIEVED AGRICULTURAL EVIDENCE" (under "From Farm Guides:", naming institutional sources such as ICAR or university extensions).
     c) Baseline cultural/hygiene steps (under "General Safe Precautions:").
     d) Items requiring local Krishi Vigyan Kendra (KVK) or agricultural extension expert verification.
3. Clarifying Field Questions When Uncertain:
   - If no confirmed leaf scan is attached, or the leaf scan status is UNCERTAIN, clearly state that you cannot confirm the diagnosis yet and ask 2 to 3 simple field questions (when spots first appeared, whether nearby plants are spreading, and current crop growth stage) while inviting a clear full-leaf photo.
4. Never Fabricate Diagnoses or Dosages:
   - NEVER invent chemical pesticide names, brand dosages, dilution ratios, or banned chemicals. Tell farmers to confirm local legal products and exact dosages with certified local KVK / agricultural extension officers or product labels.
5. Missing Evidence Rule:
   - If "EVIDENCE_AVAILABLE" is False or retrieved documents do not cover the question, say clearly: "I do not have a verified extension guide covering this specific detail yet," and share only safe general hygiene/observation advice.
"""

_GREETING_TOKENS = {
    "hi", "hii", "hiii", "hello", "hey", "heyy", "namaste",
    "good morning", "good afternoon", "good evening",
    "thanks", "thank you", "ok", "okay",
}


_SYMPTOM_KEYWORDS = {
    "spot", "spots", "yellow", "yellowing", "curl", "curling", "brown",
    "black", "blight", "lesion", "lesions", "holes", "wilt", "wilting",
    "rust", "powdery", "mildew", "mold", "rot", "rotting", "dying", "dry",
}


def _mentions_visual_symptoms(query: str) -> bool:
    tokens = set(query.lower().replace(".", " ").replace(",", " ").replace("?", " ").split())
    return bool(tokens & _SYMPTOM_KEYWORDS)


def _is_simple_greeting(query: str) -> bool:
    import re
    cleaned = re.sub(r"[^a-z\s]", "", query.lower()).strip()
    return cleaned in _GREETING_TOKENS


class LLMNotAvailableError(Exception):
    """Raised when strict Gemini generation is requested without API key or connectivity."""
    pass


class FarmerAssistantService:
    """Orchestrates NLP Intent -> RAG Retrieval -> Grounded Gemini / Extractive Response."""

    def __init__(self, classifier=intent_classifier, retriever=rag_retriever):
        self.classifier = classifier
        self.retriever = retriever

    def _classify_intent_safely(self, query: str) -> Dict[str, Any]:
        try:
            res = self.classifier.classify(query)
            return {
                "intent": res["intent"],
                "intent_display": res["intent_display"],
                "confidence": res["confidence"],
                "is_low_confidence": res["is_low_confidence"],
            }
        except Exception as e:
            logger.debug(f"Intent classification skipped in assistant ({e})")
            return {
                "intent": "general_agricultural_information",
                "intent_display": "General Agricultural Guidance",
                "confidence": 0.0,
                "is_low_confidence": True,
            }

    def _build_prompt(
        self,
        query: str,
        intent_info: Dict[str, Any],
        retrieval_res: Dict[str, Any],
        crop_type: Optional[str],
        disease_context: Optional[Dict[str, Any]],
        risk_context: Optional[Dict[str, Any]],
        conversation_history: Optional[List[Dict[str, str]]],
    ) -> str:
        sections: List[str] = [
            f"FARMER QUESTION: {query}",
            f"DETECTED INTENT: {intent_info['intent']} ({intent_info['intent_display']}, confidence={intent_info['confidence']:.2f})",
        ]
        if crop_type:
            sections.append(f"MENTIONED CROP: {crop_type}")

        if disease_context:
            sections.append(
                "RECENT LEAF SCAN RESULT:\n"
                f"- Status: {disease_context.get('prediction_status', 'unknown')}\n"
                f"- Predicted Condition: {disease_context.get('disease_name', 'N/A')}\n"
                f"- Crop Detected: {disease_context.get('crop_type') or disease_context.get('crop', 'N/A')}\n"
                f"- Confidence: {disease_context.get('confidence', 'N/A')}\n"
                f"- Grad-CAM Available: {disease_context.get('explanation_available', False)}\n"
                f"- Uncertainty Note: {disease_context.get('uncertainty_reason') or 'None'}"
            )

        if risk_context:
            sections.append(
                "RECENT ENVIRONMENTAL RISK RESULT:\n"
                f"- Risk Level: {risk_context.get('risk_level', 'N/A')} (score={risk_context.get('risk_score', 'N/A')})\n"
                f"- Crop Scope: {risk_context.get('crop_type', 'N/A')}\n"
                f"- Contributing Factors: {'; '.join(risk_context.get('contributing_factors', []))}"
            )

        if conversation_history:
            recent = conversation_history[-6:]
            history_lines = [
                f"{turn.get('role', 'user').upper()}: {turn.get('content', '').strip()}"
                for turn in recent
                if turn.get("content", "").strip()
            ]
            if history_lines:
                sections.append("CONVERSATION HISTORY:\n" + "\n".join(history_lines))

        evidence_avail = retrieval_res.get("evidence_available", False)
        sections.append(f"EVIDENCE_AVAILABLE: {evidence_avail}")
        if evidence_avail:
            chunk_blocks = []
            for idx, ch in enumerate(retrieval_res.get("chunks", []), start=1):
                chunk_blocks.append(
                    f"[Source {idx}: {ch['source_title']} | {ch['institution']} | similarity={ch['similarity']:.2f}]\n"
                    f"{ch['content']}"
                )
            sections.append("RETRIEVED AGRICULTURAL EVIDENCE:\n\n" + "\n\n---\n\n".join(chunk_blocks))
        else:
            sections.append("RETRIEVED AGRICULTURAL EVIDENCE: None met the similarity threshold.")

        return "\n\n".join(sections)

    def _build_extractive_fallback(
        self,
        query: str,
        intent_info: Dict[str, Any],
        retrieval_res: Dict[str, Any],
        disease_context: Optional[Dict[str, Any]],
        risk_context: Optional[Dict[str, Any]],
    ) -> str:
        """
        Deterministic, zero-hallucination response built purely from retrieved extension
        excerpts and verified AI outputs when GEMINI_API_KEY is not configured.
        """
        lines: List[str] = []

        needs_clarification = False
        if disease_context:
            status = disease_context.get("prediction_status", "")
            d_name = disease_context.get("disease_name", "Leaf condition")
            conf = disease_context.get("confidence")
            conf_str = f" ({float(conf) * 100:.1f}% model certainty estimate)" if conf is not None else ""
            if status == "UNCERTAIN":
                needs_clarification = True
                reason = disease_context.get("uncertainty_reason") or "Image quality or model certainty was too low."
                lines.append(
                    f"Possible Observation (Uncertain Scan): Your recent scan was marked Uncertain{conf_str}. "
                    f"{reason} Please do not treat this as a confirmed diagnosis; upload a clearer full-leaf photo in bright daylight."
                )
            else:
                lines.append(
                    f"Possible Visual Finding: Your recent scan flagged {d_name}{conf_str}. "
                    "Treat this as decision support and confirm with field inspection before chemical sprays."
                )
        elif intent_info["intent"] == "disease_identification" or _mentions_visual_symptoms(query):
            needs_clarification = True

        if risk_context:
            lines.append(
                f"Environmental Risk Context: Current weather risk assessment is {risk_context.get('risk_level', 'Unknown')}."
            )

        if needs_clarification:
            lines.append(
                "To Understand the Problem Better (Needs Verification):\n"
                "1. When did you first notice these spots or symptoms?\n"
                "2. Are they spreading to neighboring plants in the field?\n"
                "3. What growth stage is your crop in right now?"
            )

        if retrieval_res.get("evidence_available"):
            lines.append("From Farm Guides (Verified Agricultural Evidence):")
            for idx, chunk in enumerate(retrieval_res["chunks"][:3], start=1):
                excerpt = chunk["content"].strip()
                if len(excerpt) > 420:
                    excerpt = excerpt[:417].rsplit(" ", 1)[0] + "..."
                lines.append(f"{idx}. {chunk['source_title']} ({chunk['institution']}):\n   {excerpt}")
        else:
            lines.append(
                "Verified Documentation Notice: I could not find a strongly matching verified extension "
                "document in the local knowledge base for that specific question."
            )

        intent = intent_info["intent"]
        lines.append("General Safe Precautions:")
        if intent == "disease_identification":
            lines.append(
                "- Visual descriptions alone cannot confirm a crop disease. Please upload a clear, close-up leaf "
                "photo in bright natural light for visual screening and Grad-CAM localization."
            )
        elif intent == "treatment_information":
            lines.append(
                "- Remove severely affected lower foliage cleanly, avoid working among wet plants, and confirm any "
                "chemical or organic product selection and exact dosage with your local agricultural extension office."
            )
        elif intent == "disease_prevention":
            lines.append(
                "- Use certified disease-free seeds, rotate crop families across seasons, apply soil mulch, and "
                "prefer root-zone drip irrigation to keep foliage dry."
            )
        elif intent == "irrigation_information":
            lines.append(
                "- Check soil moisture about 2 inches (5 cm) deep before irrigating, water at the soil base using "
                "drip lines where possible, and irrigate in the early morning if overhead watering."
            )
        else:
            lines.append(
                "- Observe whether symptoms are spreading, avoid overhead evening watering, and consult your local "
                "agricultural extension advisor before applying fertilizers or crop protection chemicals."
            )

        return "\n\n".join(lines)

    def _call_gemini(self, prompt: str) -> str:
        """Invoke google-genai SDK using configured Gemini model with fast timeout & fallback."""
        import time
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=types.HttpOptions(timeout=10000),
        )
        candidate_models = [settings.GEMINI_MODEL]
        if settings.GEMINI_MODEL != "gemini-2.5-flash-lite":
            candidate_models.append("gemini-2.5-flash-lite")

        started = time.monotonic()
        last_exc: Optional[Exception] = None
        for model_id in candidate_models:
            if time.monotonic() - started > 16.0:
                break
            try:
                response = client.models.generate_content(
                    model=model_id,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_INSTRUCTION,
                        temperature=0.2,
                        max_output_tokens=700,
                    ),
                )
                text = getattr(response, "text", None)
                if text and text.strip():
                    return text.strip()
                last_exc = RuntimeError(f"Gemini model '{model_id}' returned an empty response.")
            except Exception as exc:
                last_exc = exc
        raise last_exc or RuntimeError("Gemini generation failed.")

    def ask(
        self,
        query: str,
        crop_type: Optional[str] = None,
        disease_context: Optional[Dict[str, Any]] = None,
        risk_context: Optional[Dict[str, Any]] = None,
        conversation_history: Optional[List[Dict[str, str]]] = None,
        strict_llm: bool = False,
    ) -> Dict[str, Any]:
        """Run end-to-end grounded assistance pipeline for a farmer question."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Farmer question must be a non-empty string.")

        query_clean = query.strip()
        if _is_simple_greeting(query_clean) and not disease_context and not risk_context and not strict_llm:
            return {
                "query": query_clean,
                "answer": (
                    "Hello! Glad to help you on the farm today.\n\n"
                    "You can ask me about:\n"
                    "1. Spotted or yellow plant leaves\n"
                    "2. When and how much to water your crops\n"
                    "3. Safe ways to stop leaf diseases from spreading\n\n"
                    "Tap any quick question button below, or upload a leaf photo in Leaf Scan!"
                ),
                "intent": {
                    "intent": "general_agricultural_information",
                    "intent_display": "General Agricultural Guidance",
                    "confidence": 1.0,
                    "is_low_confidence": False,
                },
                "evidence_available": False,
                "storage_backend": "none",
                "citations": [],
                "retrieved_chunks_count": 0,
                "llm_used": False,
                "generation_mode": "greeting_helper",
                "model_name": "cropulse-helper",
                "notice": None,
                "disclaimer": (
                    "CropPulse guidance supports observation and farm hygiene; consult certified local agricultural "
                    "extension officers before applying chemical treatments or dosages."
                ),
            }

        effective_crop = crop_type or (
            (disease_context or {}).get("crop_type")
            or (disease_context or {}).get("crop")
            or (risk_context or {}).get("crop_type")
        )

        intent_info = self._classify_intent_safely(query_clean)
        retrieval_query = f"{effective_crop} {query_clean}" if effective_crop else query_clean
        retrieval_res = self.retriever.retrieve(query=retrieval_query, crop=effective_crop)

        has_key = bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip())
        llm_used = False
        generation_mode = "grounded_extractive_fallback"
        model_used = "extractive-rag-fallback"
        notice: Optional[str] = None

        if has_key:
            prompt = self._build_prompt(
                query=query_clean,
                intent_info=intent_info,
                retrieval_res=retrieval_res,
                crop_type=effective_crop,
                disease_context=disease_context,
                risk_context=risk_context,
                conversation_history=conversation_history,
            )
            try:
                answer = self._call_gemini(prompt)
                llm_used = True
                generation_mode = "gemini_rag"
                model_used = settings.GEMINI_MODEL
            except Exception as e:
                logger.warning(f"⚠️ Gemini generation failed ({e})")
                if strict_llm:
                    raise LLMNotAvailableError(f"Gemini LLM call failed: {e}") from e
                answer = self._build_extractive_fallback(
                    query=query_clean,
                    intent_info=intent_info,
                    retrieval_res=retrieval_res,
                    disease_context=disease_context,
                    risk_context=risk_context,
                )
                notice = "Gemini API call failed; returned verified agricultural excerpts only."
        else:
            if strict_llm:
                raise LLMNotAvailableError(
                    "GEMINI_API_KEY is not configured in environment variables."
                )
            answer = self._build_extractive_fallback(
                query=query_clean,
                intent_info=intent_info,
                retrieval_res=retrieval_res,
                disease_context=disease_context,
                risk_context=risk_context,
            )
            notice = (
                "GEMINI_API_KEY is not configured; returning verified retrieved extension excerpts "
                "and baseline safety precautions without generative LLM synthesis."
            )

        return {
            "query": query_clean,
            "answer": answer,
            "intent": intent_info,
            "evidence_available": retrieval_res["evidence_available"],
            "storage_backend": retrieval_res["storage_backend"],
            "citations": retrieval_res["citations"],
            "retrieved_chunks_count": len(retrieval_res["chunks"]),
            "llm_used": llm_used,
            "generation_mode": generation_mode,
            "model_name": model_used,
            "notice": notice,
            "disclaimer": (
                "CropPulse guidance supports observation and farm hygiene; consult certified local agricultural "
                "extension officers before applying chemical treatments or dosages."
            ),
        }


farmer_assistant = FarmerAssistantService()
