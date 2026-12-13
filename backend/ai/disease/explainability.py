"""
CropPulse – PyTorch Grad-CAM Explainability Module
Generates visual saliency heatmaps highlighting leaf regions that drove disease detection
across EfficientNet-B0, MobileNetV3-Large, ResNet50, and MobileNetV2 backbones.
"""

import io
import base64
from typing import Optional, Tuple, Dict, Any
import numpy as np
from PIL import Image
import torch
import torch.nn as nn
import cv2


class GradCAM:
    """Gradient-weighted Class Activation Mapping (Grad-CAM) for PyTorch CNNs."""

    def __init__(self, model: nn.Module, target_layer: nn.Module):
        if target_layer is None:
            raise ValueError("GradCAM requires a valid convolutional target_layer.")
        self.model = model
        self.target_layer = target_layer
        self.gradients: Optional[torch.Tensor] = None
        self.activations: Optional[torch.Tensor] = None

        self._fwd_handle = self.target_layer.register_forward_hook(self._save_activation)
        self._bwd_handle = self.target_layer.register_full_backward_hook(self._save_gradient)

    def _save_activation(self, module, inp, output):
        self.activations = output.detach()

    def _save_gradient(self, module, grad_input, grad_output):
        self.gradients = grad_output[0].detach()

    def generate_heatmap(
        self,
        input_tensor: torch.Tensor,
        class_idx: Optional[int] = None,
    ) -> np.ndarray:
        """Generate normalized 2D Grad-CAM heatmap in [0.0, 1.0]."""
        self.model.zero_grad(set_to_none=True)
        tensor = input_tensor.detach().requires_grad_(True)
        output = self.model(tensor)

        if class_idx is None:
            class_idx = int(output.argmax(dim=-1).item())

        score = output[0, class_idx]
        score.backward()

        if self.gradients is None or self.activations is None:
            raise RuntimeError("Grad-CAM hooks did not capture activations/gradients.")

        pooled_gradients = torch.mean(self.gradients, dim=[0, 2, 3])
        activations = self.activations[0].clone()
        activations = activations * pooled_gradients.view(-1, 1, 1)

        heatmap = torch.sum(activations, dim=0).cpu().numpy()
        heatmap = np.maximum(heatmap, 0.0)

        max_val = float(np.max(heatmap))
        if max_val > 1e-8:
            heatmap = heatmap / max_val
        else:
            heatmap = np.zeros_like(heatmap, dtype=np.float32)

        return heatmap.astype(np.float32)

    def overlay_on_image(
        self,
        original_pil: Image.Image,
        heatmap: np.ndarray,
        alpha: float = 0.45,
    ) -> Image.Image:
        """Resize heatmap to match original image and blend with COLORMAP_JET."""
        orig_w, orig_h = original_pil.size
        orig_cv = cv2.cvtColor(np.array(original_pil.convert("RGB")), cv2.COLOR_RGB2BGR)

        resized_heatmap = cv2.resize(heatmap, (orig_w, orig_h), interpolation=cv2.INTER_LINEAR)
        heatmap_uint8 = np.uint8(np.clip(255.0 * resized_heatmap, 0, 255))

        colored_heatmap = cv2.applyColorMap(heatmap_uint8, cv2.COLORMAP_JET)
        overlay = cv2.addWeighted(colored_heatmap, alpha, orig_cv, 1.0 - alpha, 0)
        overlay_rgb = cv2.cvtColor(overlay, cv2.COLOR_BGR2RGB)
        return Image.fromarray(overlay_rgb)

    def summarize_heatmap(self, heatmap: np.ndarray) -> Dict[str, Any]:
        """Compute simple localization stats for diagnostics and error analysis."""
        high_focus_ratio = float(np.mean(heatmap >= 0.5))
        peak_y, peak_x = np.unravel_index(int(np.argmax(heatmap)), heatmap.shape)
        h, w = heatmap.shape
        return {
            "focus_coverage_pct": round(high_focus_ratio * 100.0, 2),
            "peak_y_norm": round(float(peak_y) / max(1, h - 1), 3),
            "peak_x_norm": round(float(peak_x) / max(1, w - 1), 3),
        }

    def close(self):
        """Clean up forward and backward hooks."""
        if getattr(self, "_fwd_handle", None) is not None:
            self._fwd_handle.remove()
            self._fwd_handle = None
        if getattr(self, "_bwd_handle", None) is not None:
            self._bwd_handle.remove()
            self._bwd_handle = None


def generate_gradcam_explanation(
    model: nn.Module,
    target_layer: nn.Module,
    input_tensor: torch.Tensor,
    original_pil: Image.Image,
    class_idx: Optional[int] = None,
) -> Tuple[bytes, str]:
    """Generate a Grad-CAM image overlay as JPEG bytes and base64 data URI."""
    grad_cam = GradCAM(model=model, target_layer=target_layer)
    try:
        heatmap = grad_cam.generate_heatmap(input_tensor, class_idx=class_idx)
        overlay_pil = grad_cam.overlay_on_image(original_pil, heatmap)

        buffer = io.BytesIO()
        overlay_pil.save(buffer, format="JPEG", quality=85)
        image_bytes = buffer.getvalue()
        b64_str = base64.b64encode(image_bytes).decode("utf-8")
        data_uri = f"data:image/jpeg;base64,{b64_str}"
        return image_bytes, data_uri
    finally:
        grad_cam.close()
