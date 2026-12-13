"""
CropPulse – Standalone Disease Model Inference CLI
Allows developers and agronomists to test image classification and Grad-CAM from the command line.
"""

import argparse
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import torch
from backend.ai.disease.preprocessing import preprocess_image
from backend.ai.disease.model import build_disease_model
from backend.ai.disease.model_manager import DISEASE_CLASSES, DISEASE_CLASSES_DISPLAY
from backend.ai.disease.explainability import generate_gradcam_explanation


def run_inference(image_path: str, model_path: str, output_heatmap: str = None):
    """Run CLI inference on a single image."""
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}")

    with open(image_path, "rb") as f:
        image_bytes = f.read()

    input_tensor, pil_image = preprocess_image(image_bytes)
    input_tensor = input_tensor.to(device)

    checkpoint = torch.load(model_path, map_location=device, weights_only=False)
    arch = "auto"
    classes = DISEASE_CLASSES
    if isinstance(checkpoint, dict):
        arch = checkpoint.get("architecture", "auto")
        classes = checkpoint.get("classes", DISEASE_CLASSES)
        state_dict = checkpoint.get("state_dict", checkpoint)
    else:
        state_dict = checkpoint

    model = build_disease_model(
        num_classes=len(classes),
        pretrained=False,
        architecture=arch,
        state_dict=state_dict,
    ).to(device)

    if any(k.startswith("backbone.") for k in state_dict.keys()):
        model.load_state_dict(state_dict)
    else:
        model.backbone.load_state_dict(state_dict)
    model.eval()

    with torch.inference_mode():
        logits = model(input_tensor)
        probs = torch.softmax(logits, dim=-1)[0]

    top_probs, top_indices = torch.topk(probs, k=min(3, len(classes)))
    top_class = classes[top_indices[0].item()]

    print(f"\nArchitecture: {getattr(model, 'architecture_name', arch)}")
    print(f"Top Prediction: {DISEASE_CLASSES_DISPLAY.get(top_class, top_class)}")
    print(f"Confidence: {top_probs[0].item() * 100:.2f}%\n")

    for i in range(len(top_indices)):
        cls_key = classes[top_indices[i].item()]
        print(f"  {i+1}. {DISEASE_CLASSES_DISPLAY.get(cls_key, cls_key)}: {top_probs[i].item() * 100:.2f}%")

    if output_heatmap:
        target_layer = model.get_features_layer()
        with torch.enable_grad():
            img_bytes, _ = generate_gradcam_explanation(
                model=model,
                target_layer=target_layer,
                input_tensor=input_tensor.clone(),
                original_pil=pil_image,
                class_idx=top_indices[0].item(),
            )
        with open(output_heatmap, "wb") as f:
            f.write(img_bytes)
        print(f"\nGrad-CAM heatmap saved to: {output_heatmap}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CropPulse Disease Detection CLI")
    parser.add_argument("--image", required=True, help="Path to leaf image")
    parser.add_argument("--model", default="./ai_models/disease_model/disease_model.pth", help="Path to .pth checkpoint")
    parser.add_argument("--heatmap", default=None, help="Optional output path for Grad-CAM overlay")
    args = parser.parse_args()

    run_inference(args.image, args.model, args.heatmap)
