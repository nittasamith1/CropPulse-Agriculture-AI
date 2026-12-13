"""
CropPulse – PyTorch Disease Predictor with TTA, Calibration & Farmer-Safe Gating
Executes 4-view Test-Time Augmented leaf disease inference with automatic
low-quality restoration, temperature scaling, crop-scoped normalization,
uncertainty/OOD gating, and Grad-CAM visual explanations.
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
from backend.ai.disease.preprocessing import (
    build_tta_tensors,
    preprocess_image_with_quality,
)


MIN_TOP2_MARGIN = 0.10
MAX_NORMALIZED_ENTROPY = 0.72
CROP_MISMATCH_RAW_PROB_THRESHOLD = 0.70


def format_farmer_disease_name(class_key: str) -> str:
    """Turn PlantVillage / class keys into clean, readable farmer-facing titles."""
    base = DISEASE_CLASSES_DISPLAY.get(class_key, class_key.replace("___", " – ").replace("_", " "))
    base = base.replace("Corn (maize)", "Maize")
    base = base.replace("Tomato – Tomato ", "Tomato – ")
    base = base.replace("Pepper, bell", "Pepper")
    base = base.replace(" – healthy", " – Healthy Leaf")
    return " ".join(base.split())


class DiseasePredictionError(Exception):
    """Custom exception for disease prediction errors."""
    pass


class ModelNotAvailableError(DiseasePredictionError):
    """Raised when the disease model weights are not loaded."""
    pass


class DiseasePredictor:
    """Reliable PyTorch leaf disease classification predictor with TTA and Grad-CAM."""

    def __init__(self, manager=disease_model_manager):
        self.manager = manager

    def predict(
        self,
        image_bytes: bytes,
        crop_hint: Optional[str] = None,
        generate_explanation: bool = True,
    ) -> Dict[str, Any]:
        """Run TTA inference and apply multi-layer reliability safeguards."""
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

        # 4-view Test-Time Augmentation averaged in calibrated probability space
        tta_views = build_tta_tensors(pil_image)
        view_probs = []
        with torch.inference_mode():
            for view_t in tta_views:
                v_logits = model(view_t.unsqueeze(0).to(device))
                view_probs.append(F.softmax(v_logits / temperature, dim=-1)[0])
        raw_probabilities = torch.stack(view_probs, dim=0).mean(dim=0)

        num_classes = len(self.manager.classes)
        raw_top_idx = int(torch.argmax(raw_probabilities).item())
        raw_top_prob = float(raw_probabilities[raw_top_idx].item())
        raw_top_class = self.manager.classes[raw_top_idx]
        raw_predicted_crop = self._extract_crop_name(raw_top_class)

        # ── Multi-Layer Reliability & Crop Scope Gating ───────────────────────
        uncertainty_reasons: List[str] = []
        crop_warning: Optional[str] = None
        is_supported_crop = True
        crop_mismatch = False
        mapped_hint: Optional[str] = None
        active_probabilities = raw_probabilities

        trained_target_crops = get_trained_target_crops(self.manager.classes)
        trained_display = ", ".join(sorted(trained_target_crops)) if trained_target_crops else "supported crops"

        if crop_hint and crop_hint.strip():
            mapped_hint = normalize_target_crop(crop_hint)
            if mapped_hint is None:
                is_supported_crop = False
                crop_warning = (
                    f"'{crop_hint.strip()}' is outside CropPulse's {len(TARGET_CROP_NAMES)} priority crops "
                    f"({', '.join(TARGET_CROP_NAMES)})."
                )
                uncertainty_reasons.append(crop_warning)
            elif trained_target_crops and mapped_hint not in trained_target_crops:
                is_supported_crop = False
                crop_warning = (
                    f"Photo scanning is currently active for {trained_display}. "
                    f"For {mapped_hint}, ask Farm Helper below or check the leaf with your local agriculture officer."
                )
                uncertainty_reasons.append(crop_warning)
            else:
                if (
                    raw_predicted_crop.lower() != mapped_hint.lower()
                    and raw_top_prob >= CROP_MISMATCH_RAW_PROB_THRESHOLD
                ):
                    crop_mismatch = True
                    crop_warning = (
                        f"This photo looks different from a {mapped_hint} leaf (looks closer to {raw_predicted_crop}). "
                        "Choose Auto Detect or check that you picked the right crop."
                    )
                    uncertainty_reasons.append(crop_warning)
                else:
                    # Scope probability mass to classes matching the farmer's chosen trained crop
                    crop_indices = [
                        i for i, ck in enumerate(self.manager.classes)
                        if self._extract_crop_name(ck).lower() == mapped_hint.lower()
                    ]
                    if len(crop_indices) >= 2:
                        mask = torch.zeros_like(raw_probabilities)
                        idx_t = torch.tensor(crop_indices, dtype=torch.long, device=raw_probabilities.device)
                        mask[idx_t] = raw_probabilities[idx_t]
                        mass = float(mask.sum().item())
                        if mass > 1e-6:
                            active_probabilities = mask / mass

        top_k = min(3, num_classes)
        top_probs, top_indices = torch.topk(active_probabilities, k=top_k)

        top_idx = int(top_indices[0].item())
        confidence = float(top_probs[0].item())
        second_conf = float(top_probs[1].item()) if top_k >= 2 else 0.0
        confidence_margin = confidence - second_conf

        # Normalized Shannon entropy in [0, 1] as an uncertainty signal
        probs_np = active_probabilities.detach().cpu().clamp(min=1e-9)
        entropy = float(-(probs_np * torch.log(probs_np)).sum().item())
        max_entropy = math.log(max(2, num_classes))
        normalized_entropy = round(entropy / max_entropy, 4) if max_entropy > 0 else 0.0

        class_key = self.manager.classes[top_idx]
        display_name = format_farmer_disease_name(class_key)
        predicted_crop = self._extract_crop_name(class_key)
        raw_is_healthy_class = "healthy" in class_key.lower()

        if not image_quality["quality_passed"]:
            uncertainty_reasons.append(image_quality["quality_warning"])

        confidence_threshold = settings.MODEL_CONFIDENCE_THRESHOLD
        if is_supported_crop and not crop_mismatch:
            if confidence < confidence_threshold:
                uncertainty_reasons.append(
                    "The spots on this photo were not clear enough to confirm a specific problem. "
                    "Take 1 closer, bright daylight photo of a single leaf."
                )
            elif num_classes >= 2 and confidence_margin < MIN_TOP2_MARGIN:
                uncertainty_reasons.append(
                    "Two conditions look very similar in this photo. Take a closer, sharper daylight photo or ask Farm Helper."
                )
            elif normalized_entropy > MAX_NORMALIZED_ENTROPY:
                uncertainty_reasons.append(
                    "The leaf pattern looks unusual or mixed. Please upload a clearer single-leaf photo or consult a local agriculture officer."
                )

        if uncertainty_reasons:
            is_healthy = False
            prediction_status = "UNCERTAIN"
            if not is_supported_crop:
                crop_label = mapped_hint or (crop_hint.strip() if crop_hint else "This Crop")
                display_name = f"Photo Scan Coming Soon for {crop_label}"
            elif crop_mismatch:
                display_name = f"Leaf Does Not Match {mapped_hint or 'Selected Crop'}"
            else:
                display_name = "Could Not Confirm Clearly — Retake Photo"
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
                "display_name": format_farmer_disease_name(c_key),
                "confidence": round(float(prob.item()), 4),
            })

        # Generate Grad-CAM only when model confirms a disease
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
            "crop": mapped_hint if (mapped_hint and not crop_mismatch) else predicted_crop,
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
