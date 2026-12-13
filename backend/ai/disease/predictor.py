"""
CropPulse – PyTorch Disease Predictor with Reliability & Safety Gating
Executes leaf disease inference with image quality checks (blur, lighting, foliage),
confidence/margin gating, unsupported-crop checks, crop-mismatch detection, and Grad-CAM.
"""

import math
from typing import Dict, Any, List, Optional
from loguru import logger

try:
    import torch
    import torch.nn.functional as F
    TORCH_AVAILABLE = True
except ImportError:
    torch = None
    F = None
    TORCH_AVAILABLE = False

from backend.config import settings
from backend.ai.crop_catalog import (
    TARGET_CROP_NAMES,
    extract_crop_name,
    get_trained_target_crops,
    normalize_target_crop,
)
from backend.ai.disease.model_manager import disease_model_manager, DISEASE_CLASSES_DISPLAY
from backend.ai.disease.preprocessing import preprocess_image_with_quality


MIN_TOP2_MARGIN = 0.15
MAX_NORMALIZED_ENTROPY = 0.72


class DiseasePredictionError(Exception):
    """Custom exception for disease prediction errors."""
    pass


class ModelNotAvailableError(DiseasePredictionError):
    """Raised when the disease model weights are not loaded."""
    pass


class DiseasePredictor:
    """Reliable PyTorch leaf disease classification predictor with Grad-CAM."""

    def __init__(self, manager=disease_model_manager):
        self.manager = manager

    def predict(
        self,
        image_bytes: bytes,
        crop_hint: Optional[str] = None,
        generate_explanation: bool = True,
    ) -> Dict[str, Any]:
        """Run inference and apply multi-layer reliability safeguards."""
        model = self.manager.get_model()
        if model is None:
            logger.warning("Prediction requested but disease model is not available.")
            raise ModelNotAvailableError(
                "Disease detection model is not available. Please place trained weights (.pth) at DISEASE_MODEL_PATH."
            )

        input_tensor, pil_image, image_quality = preprocess_image_with_quality(image_bytes)

        device = getattr(self.manager, "device", "cpu")
        input_tensor = input_tensor.to(device)

        raw_temp = getattr(self.manager, "temperature", 1.0)
        temperature = float(raw_temp) if isinstance(raw_temp, (int, float)) and raw_temp > 0 else 1.0
        confidence_calibrated = bool(getattr(self.manager, "confidence_calibrated", False)) is True

        with torch.inference_mode():
            logits = model(input_tensor)
            scaled_logits = logits / temperature
            probabilities = F.softmax(scaled_logits, dim=-1)[0]

        num_classes = len(self.manager.classes)
        top_k = min(3, num_classes)
        top_probs, top_indices = torch.topk(probabilities, k=top_k)

        top_idx = int(top_indices[0].item())
        confidence = float(top_probs[0].item())
        second_conf = float(top_probs[1].item()) if top_k >= 2 else 0.0
        confidence_margin = confidence - second_conf

        # Normalized Shannon entropy in [0, 1] as an uncertainty signal
        probs_np = probabilities.detach().cpu().clamp(min=1e-9)
        entropy = float(-(probs_np * torch.log(probs_np)).sum().item())
        max_entropy = math.log(max(2, num_classes))
        normalized_entropy = round(entropy / max_entropy, 4) if max_entropy > 0 else 0.0

        class_key = self.manager.classes[top_idx]
        display_name = DISEASE_CLASSES_DISPLAY.get(class_key, class_key)
        predicted_crop = self._extract_crop_name(class_key)
        raw_is_healthy_class = "healthy" in class_key.lower()

        # ── Multi-Layer Reliability & Safety Gating ───────────────────────────
        uncertainty_reasons: List[str] = []
        crop_warning: Optional[str] = None
        is_supported_crop = True
        crop_mismatch = False

        if crop_hint and crop_hint.strip():
            mapped_hint = normalize_target_crop(crop_hint)
            if mapped_hint is None:
                is_supported_crop = False
                crop_warning = (
                    f"Crop '{crop_hint.strip()}' is outside the {len(TARGET_CROP_NAMES)} priority crops supported by CropPulse "
                    f"({', '.join(TARGET_CROP_NAMES)})."
                )
                uncertainty_reasons.append(crop_warning)
            else:
                trained_target_crops = get_trained_target_crops(self.manager.classes)
                if trained_target_crops and mapped_hint not in trained_target_crops:
                    is_supported_crop = False
                    trained_list = ", ".join(sorted(trained_target_crops))
                    crop_warning = (
                        f"'{mapped_hint}' is in CropPulse's priority Indian crop roadmap, but the loaded "
                        f"model checkpoint currently contains trained classes only for: {trained_list}. "
                        f"Place labeled '{mapped_hint}' leaf images in datasets/disease/dataset/ and retrain to enable {mapped_hint} scanning."
                    )
                    uncertainty_reasons.append(crop_warning)
                elif mapped_hint.lower() != predicted_crop.lower():
                    crop_mismatch = True
                    crop_warning = (
                        f"Selected crop '{mapped_hint}' does not match visual prediction '{predicted_crop}'. "
                        "Please verify the uploaded leaf matches the selected crop."
                    )
                    uncertainty_reasons.append(crop_warning)

        if not image_quality["quality_passed"]:
            uncertainty_reasons.append(image_quality["quality_warning"])

        confidence_threshold = settings.MODEL_CONFIDENCE_THRESHOLD
        if confidence < confidence_threshold:
            uncertainty_reasons.append(
                f"Model confidence ({confidence * 100:.1f}%) is below the reliability threshold ({confidence_threshold * 100:.0f}%)."
            )
        elif num_classes >= 2 and confidence_margin < MIN_TOP2_MARGIN:
            uncertainty_reasons.append(
                f"Top predictions are too close (margin {confidence_margin * 100:.1f}% < {MIN_TOP2_MARGIN * 100:.0f}%)."
            )
        elif normalized_entropy > MAX_NORMALIZED_ENTROPY:
            uncertainty_reasons.append(
                f"High prediction uncertainty across classes (entropy={normalized_entropy:.2f} > {MAX_NORMALIZED_ENTROPY:.2f}), suggesting an unknown disease or unfamiliar sample."
            )

        if uncertainty_reasons:
            is_healthy = False
            prediction_status = "UNCERTAIN"
            logger.info(
                f"Prediction gated as UNCERTAIN: class='{class_key}', conf={confidence:.4f}, "
                f"reasons={uncertainty_reasons}"
            )
        else:
            is_healthy = raw_is_healthy_class
            prediction_status = "HEALTHY" if raw_is_healthy_class else "DISEASE_DETECTED"

        severity = self._compute_severity(confidence, is_healthy, prediction_status)

        top_3: List[Dict[str, Any]] = []
        for prob, idx in zip(top_probs, top_indices):
            c_key = self.manager.classes[int(idx.item())]
            top_3.append({
                "class_key": c_key,
                "display_name": DISEASE_CLASSES_DISPLAY.get(c_key, c_key),
                "confidence": round(float(prob.item()), 4),
            })

        # Generate Grad-CAM only when model confirms a disease (avoid misleading heatmaps on UNCERTAIN/invalid)
        explanation_data_uri = None
        explanation_available = False
        if generate_explanation and prediction_status == "DISEASE_DETECTED":
            try:
                from backend.ai.disease.explainability import generate_gradcam_explanation
                target_layer = model.get_features_layer()
                with torch.enable_grad():
                    _, explanation_data_uri = generate_gradcam_explanation(
                        model=model,
                        target_layer=target_layer,
                        input_tensor=input_tensor.clone(),
                        original_pil=pil_image,
                        class_idx=top_idx,
                    )
                    explanation_available = True
            except Exception as e:
                logger.warning(f"Grad-CAM generation failed: {e}")
                explanation_available = False

        return {
            "disease_class_key": class_key,
            "disease_name": display_name,
            "crop": predicted_crop,
            "confidence": round(confidence, 4),
            "confidence_margin": round(confidence_margin, 4),
            "normalized_entropy": normalized_entropy,
            "confidence_calibrated": confidence_calibrated,
            "temperature": round(temperature, 4),
            "severity": severity,
            "is_healthy": is_healthy,
            "prediction_status": prediction_status,
            "is_supported_crop": is_supported_crop,
            "crop_mismatch": crop_mismatch,
            "crop_warning": crop_warning,
            "quality_warning": image_quality["quality_warning"],
            "image_quality": image_quality,
            "uncertainty_reason": " ".join(uncertainty_reasons) if uncertainty_reasons else None,
            "top_3": top_3,
            "explanation_available": explanation_available,
            "explanation_data_uri": explanation_data_uri,
            "model_architecture": getattr(self.manager, "architecture", "Unknown"),
            "model_version": self.manager.version,
        }

    def _compute_severity(self, confidence: float, is_healthy: bool, status: str = "") -> str:
        if status == "UNCERTAIN":
            return "uncertain"
        if is_healthy or status == "HEALTHY":
            return "healthy"
        if confidence >= 0.85:
            return "severe"
        if confidence >= 0.65:
            return "moderate"
        return "mild"

    def _extract_crop_name(self, class_key: str) -> str:
        return extract_crop_name(class_key)


disease_predictor = DiseasePredictor()
