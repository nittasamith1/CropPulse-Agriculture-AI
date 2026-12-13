"""
CropPulse – Crop Risk Intelligence Service
Delegates environmental crop disease risk prediction to the trained ML RiskPredictor
and persists assessments to PostgreSQL.
"""

from typing import Dict, Any, Optional
from loguru import logger

from backend.ai.risk.predictor import risk_predictor
from backend.repositories.prediction_repository import prediction_repository
from backend.utils.helpers import generate_id, utc_now


class RiskService:
    def __init__(self, predictor=risk_predictor, repo=prediction_repository):
        self.predictor = predictor
        self.repo = repo

    async def predict_disease_risk(
        self,
        temperature: float,
        humidity: float,
        rainfall: float = 0.0,
        month: int = 6,
        crop_type: str = "Grapevine",
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Run ML risk prediction, persist assessment, and return response payload."""
        prediction = self.predictor.predict(
            temperature=temperature,
            humidity=humidity,
            rainfall=rainfall,
            month=month,
            crop_type=crop_type,
        )

        record = {
            "assessment_id": generate_id("risk"),
            "user_id": user_id,
            "temperature": temperature,
            "humidity": humidity,
            "rainfall": rainfall,
            "month": month,
            **prediction,
            "created_at": utc_now(),
        }

        try:
            await self.repo.save_risk_assessment(record)
        except Exception as e:
            logger.debug(f"Risk assessment persistence skipped ({e})")

        return record


risk_service = RiskService()
