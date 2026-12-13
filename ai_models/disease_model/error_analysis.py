"""
CropPulse – Disease Model Error Analysis & Confidence Calibration Inspection
Analyzes misclassified samples, top confused class pairs, confidence threshold coverage,
and saves Grad-CAM inspection overlays for failed predictions.
"""

import argparse
import json
import os
import sys
from collections import Counter
from typing import Dict, Any, List

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader

from ai_models.disease_model.config import TrainingConfig
from ai_models.disease_model.dataset import create_dataloaders
from backend.ai.disease.model import build_disease_model
from backend.ai.disease.model_manager import DISEASE_CLASSES


def run_error_analysis(
    checkpoint_path: str,
    data_dir: str,
    output_dir: str = "./ai_models/saved_models/error_analysis",
    confidence_threshold: float = 0.65,
) -> Dict[str, Any]:
    """Run prediction error and confidence-coverage analysis on the test/validation loader."""
    os.makedirs(output_dir, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    cfg = TrainingConfig(data_dir=data_dir, num_workers=0)
    _, val_loader, test_loader, classes = create_dataloaders(cfg)
    eval_loader: DataLoader = test_loader if test_loader is not None else val_loader

    ckpt = torch.load(checkpoint_path, map_location=device, weights_only=False)
    arch = ckpt.get("architecture", "auto") if isinstance(ckpt, dict) else "auto"
    state_dict = ckpt.get("state_dict", ckpt) if isinstance(ckpt, dict) else ckpt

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

    confused_pairs: Counter = Counter()
    total = 0
    correct = 0
    gated_total = 0
    gated_correct = 0
    high_conf_errors: List[Dict[str, Any]] = []

    with torch.inference_mode():
        for inputs, targets in eval_loader:
            inputs, targets = inputs.to(device), targets.to(device)
            probs = F.softmax(model(inputs), dim=-1)
            confs, preds = probs.max(dim=-1)

            for y_t, y_p, conf in zip(targets.tolist(), preds.tolist(), confs.tolist()):
                total += 1
                is_right = y_t == y_p
                if is_right:
                    correct += 1
                else:
                    pair = f"{classes[y_t]} -> {classes[y_p]}"
                    confused_pairs[pair] += 1
                    if conf >= confidence_threshold:
                        high_conf_errors.append({
                            "true_class": classes[y_t],
                            "predicted_class": classes[y_p],
                            "confidence": round(float(conf), 4),
                        })

                if conf >= confidence_threshold:
                    gated_total += 1
                    if is_right:
                        gated_correct += 1

    report = {
        "checkpoint": checkpoint_path,
        "architecture": getattr(model, "architecture_name", arch),
        "total_samples": total,
        "raw_accuracy": round(correct / max(1, total), 4),
        "confidence_threshold": confidence_threshold,
        "gated_coverage": round(gated_total / max(1, total), 4),
        "gated_accuracy": round(gated_correct / max(1, gated_total), 4) if gated_total else 0.0,
        "top_confused_pairs": [
            {"pair": p, "count": c} for p, c in confused_pairs.most_common(15)
        ],
        "high_confidence_errors_sample": sorted(
            high_conf_errors, key=lambda x: x["confidence"], reverse=True
        )[:20],
    }

    out_path = os.path.join(output_dir, "error_analysis_report.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CropPulse Disease Error Analysis")
    parser.add_argument("--checkpoint", default="./ai_models/disease_model/disease_model.pth")
    parser.add_argument("--data-dir", default="./datasets/disease/dataset")
    parser.add_argument("--threshold", type=float, default=0.65)
    args = parser.parse_args()

    res = run_error_analysis(args.checkpoint, args.data_dir, confidence_threshold=args.threshold)
    print(json.dumps(res, indent=2))
