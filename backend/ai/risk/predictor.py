"""
CropPulse – ML Environmental Disease Risk Predictor
Runs inference using the trained ML pipeline and produces calibrated probabilities,
Low/Medium/High tiers, contributing factor explanations, and explicit scope notices.
"""

from typing import Dict, Any, List, Optional
import pandas as pd
from loguru import logger

from ai_models.risk_model.preprocessing import (
    SUPPORTED_RISK_CROPS,
    probability_to_risk_tier,
)
from backend.ai.risk.model_manager import risk_model_manager


class RiskPredictionError(Exception):
    """Base error for ML disease risk prediction."""
    pass


class RiskModelNotAvailableError(RiskPredictionError):
    """Raised when the trained risk model artifact is not loaded."""
    pass


class RiskPredictor:
    """Supervised ML predictor for environmental fungal disease risk."""

    def __init__(self, manager=risk_model_manager):
        self.manager = manager

    def predict(
        self,
        temperature: float,
        humidity: float,
        rainfall: float = 0.0,
        month: int = 6,
        crop_type: str = "Grapevine",
    ) -> Dict[str, Any]:
        """
        Predict environmental crop disease risk using the loaded ML model.

        Raises:
            RiskModelNotAvailableError: If risk_model.pkl is missing or unloaded.
        """
        pipeline = self.manager.get_pipeline()
        if pipeline is None:
            logger.warning("Risk prediction requested but ML risk model is not loaded.")
            raise RiskModelNotAvailableError(
                "Environmental disease risk model is not available. "
                "Please train or place 'risk_model.pkl' at the configured RISK_MODEL_PATH."
            )

        input_df = pd.DataFrame(
            [
                {
                    "temperature": float(temperature),
                    "humidity": float(humidity),
                    "rainfall": float(rainfall),
                    "month": int(month),
                }
            ]
        )

        probs = pipeline.predict_proba(input_df)[0]
        prob_low_risk = float(probs[0])
        prob_disease = float(probs[1])
        risk_level = probability_to_risk_tier(prob_disease)

        crop_clean = (crop_type or "Grapevine").strip()
        is_supported_crop = crop_clean.lower() in {c.lower() for c in SUPPORTED_RISK_CROPS}

        crop_scope_warning: Optional[str] = None
        if not is_supported_crop:
            crop_scope_warning = (
                f"Note: The current ML risk model was trained on Grapevine field data (AgriDataValue). "
                f"Results for '{crop_clean}' are environmental fungal-risk estimates and have not been "
                f"validated on {crop_clean}-specific field records."
            )

        factors = self._explain_factors(
            temperature=temperature,
            humidity=humidity,
            rainfall=rainfall,
            month=month,
            prob_disease=prob_disease,
        )

        # Tier breakdown mapped cleanly from probability
        probabilities = {
            "no_disease_probability": round(prob_low_risk, 4),
            "disease_risk_probability": round(prob_disease, 4),
        }

        return {
            "crop_type": crop_clean,
            "is_supported_crop": is_supported_crop,
            "crop_scope_warning": crop_scope_warning,
            "risk_level": risk_level,
            "risk_score": int(round(prob_disease * 100)),
            "disease_probability": round(prob_disease, 4),
            "probabilities": probabilities,
            "contributing_factors": factors,
            "model_algorithm": self.manager.model_name,
            "model_version": self.manager.version,
            "disclaimer": (
                "Predicted using a supervised ML model trained on AgriDataValue Grapevine IoT field data "
                "(temperature, humidity, rainfall, month). Does not include soil pH or crop growth stage."
            ),
        }

    def _explain_factors(
        self,
        temperature: float,
        humidity: float,
        rainfall: float,
        month: int,
        prob_disease: float,
    ) -> List[str]:
        """Generate plain-language farmer explanations aligned with observed environmental values."""
        factors: List[str] = []
        if 18.0 <= temperature <= 30.0:
            factors.append(
                f"Moderate-to-warm temperature ({temperature:.1f}°C) falls in the active fungal growth window."
            )
        elif temperature < 10.0:
            factors.append(
                f"Cool temperature ({temperature:.1f}°C) slows fungal spore development."
            )
        else:
            factors.append(f"Ambient temperature is {temperature:.1f}°C.")

        if humidity >= 75.0:
            factors.append(
                f"High relative humidity ({humidity:.1f}%) favors leaf wetness and spore germination."
            )
        elif humidity < 50.0:
            factors.append(
                f"Low relative humidity ({humidity:.1f}%) limits moisture-dependent foliar fungi."
            )

        if rainfall > 0.1:
            factors.append(
                f"Measured rainfall ({rainfall:.2f} mm) can splash spores and prolong canopy moisture."
            )

        if 4 <= month <= 8:
            factors.append(
                f"Calendar month ({month}) falls within peak spring-summer foliar disease season."
            )

        if not factors:
            factors.append(
                f"Combined environmental conditions yield a {prob_disease * 100:.1f}% fungal risk probability."
            )
        return factors


risk_predictor = RiskPredictor()
