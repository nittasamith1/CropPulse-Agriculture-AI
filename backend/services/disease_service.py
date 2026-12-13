"""
CropPulse – Disease Detection Business Service
Coordinates validation, file storage, PyTorch inference, Grad-CAM, agronomic recommendations,
and database persistence.
"""

from typing import Dict, Any, Optional
from loguru import logger
from fastapi import UploadFile

from backend.ai.disease.predictor import disease_predictor, ModelNotAvailableError
from backend.db.session import run_db
from backend.ai.intelligence.recommendation_engine import get_disease_recommendations
from backend.services.file_service import file_service
from backend.repositories.prediction_repository import prediction_repository
from backend.utils.helpers import generate_id, utc_now
from backend.utils.validators import validate_image_upload

# Shown when model confidence is below threshold
_UNCERTAIN_RECOMMENDATIONS = {
    "treatments": [
        "AI prediction confidence is too low for reliable treatment advice.",
        "Upload a clear, close-up image of the affected leaf in good natural lighting.",
        "Ensure the leaf fills at least 60% of the frame and is in sharp focus.",
    ],
    "prevention": [
        "Monitor the plant daily for visible symptom changes.",
        "Consult a local agricultural extension officer if symptoms persist or worsen.",
    ],
    "pesticides": ["No pesticide recommendation — diagnosis is uncertain. Do not apply chemicals without confirmed diagnosis."],
    "organic": ["No organic remedy recommendation — diagnosis uncertain."],
}


class DiseaseService:
    def __init__(self, predictor=disease_predictor, pred_repo=prediction_repository):
        self.predictor = predictor
        self.pred_repo = pred_repo

    async def detect_disease(
        self,
        file: UploadFile,
        user_id: str,
        farm_id: Optional[str] = None,
        crop_type: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process uploaded leaf image through the complete disease intelligence pipeline.
        """
        # 1. Validate file strictly
        image_bytes = await validate_image_upload(file)

        # 2. Upload leaf image to storage
        filename = file.filename or "leaf.jpg"
        content_type = file.content_type or "image/jpeg"
        image_url = await file_service.upload_file(
            content=image_bytes,
            filename=filename,
            content_type=content_type,
            metadata={"user_id": user_id, "category": "leaf"},
        )

        # 3. PyTorch Model Inference (run off event loop)
        # Raises ModelNotAvailableError if weights are missing
        pred_result = await run_db(
            self.predictor.predict, image_bytes=image_bytes, crop_hint=crop_type
        )

        # 4. Resolve Agronomic Recommendations
        # UNCERTAIN predictions get a generic "retake image" response,
        # not disease-specific treatments.
        detected_crop = crop_type or pred_result["crop"]
        prediction_status = pred_result.get("prediction_status", "UNCERTAIN")
        if prediction_status == "UNCERTAIN":
            recommendations = _UNCERTAIN_RECOMMENDATIONS
        else:
            recommendations = get_disease_recommendations(
                disease_class_key=pred_result["disease_class_key"],
                is_healthy=pred_result["is_healthy"],
            )

        # 5. Build Document Record
        prediction_id = generate_id("dpred")
        now = utc_now()

        prediction_doc = {
            "prediction_id": prediction_id,
            "user_id": user_id,
            "farm_id": farm_id,
            "image_url": image_url,
            "disease_name": pred_result["disease_name"],
            "disease_class_key": pred_result["disease_class_key"],
            "confidence": pred_result["confidence"],
            "confidence_margin": pred_result.get("confidence_margin"),
            "normalized_entropy": pred_result.get("normalized_entropy"),
            "prediction_status": prediction_status,
            "severity": pred_result["severity"],
            "is_healthy": pred_result["is_healthy"],
            "crop_type": detected_crop,
            "is_supported_crop": pred_result.get("is_supported_crop", True),
            "crop_mismatch": pred_result.get("crop_mismatch", False),
            "crop_warning": pred_result.get("crop_warning"),
            "quality_warning": pred_result.get("quality_warning"),
            "image_quality": pred_result.get("image_quality"),
            "uncertainty_reason": pred_result.get("uncertainty_reason"),
            "treatments": recommendations.get("treatments", []),
            "prevention_tips": recommendations.get("prevention", []),
            "recommended_pesticides": recommendations.get("pesticides", []),
            "organic_remedies": recommendations.get("organic", []),
            "organic_alternatives": recommendations.get("organic", []),
            "top_3": pred_result.get("top_3", []),
            "explanation_available": pred_result.get("explanation_available", False),
            "explanation_data_uri": pred_result.get("explanation_data_uri"),
            "notes": notes,
            "model_architecture": pred_result.get("model_architecture", "Unknown"),
            "model_version": pred_result.get("model_version", "1.0.0"),
            "created_at": now,
        }

        # 6. Persist prediction
        await self.pred_repo.save_disease_prediction(prediction_doc)

        return prediction_doc


disease_service = DiseaseService()
