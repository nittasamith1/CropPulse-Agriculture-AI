"""
CropPulse – Independent External & Field Validation Harness
Evaluates a trained disease checkpoint on strictly unseen real-world datasets
(e.g., PlantDoc, Digital Green, or expert-verified local farm photos) without
mixing them into training. Measures:
  - Known-class raw Accuracy, Macro-F1, ECE, Brier Score
  - Selective accuracy vs. coverage under confidence + margin + entropy gating
  - Unknown/OOD class UNCERTAIN rejection rate (never forcing unknown crops/diseases)
  - Field manifest validation (plant_session_id, expert_verified, growth_stage, conditions)

Usage:
    python -m ai_models.disease_model.field_validation --data-dir ./datasets/disease/external_test
    python -m ai_models.disease_model.field_validation --manifest ./datasets/disease/field_validation_manifest.csv
"""

import argparse
import csv
import json
import os
import sys
import time
from collections import Counter
from typing import Any, Dict, List, Optional

import torch
import torch.nn.functional as F
from PIL import Image

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from ai_models.disease_model.calibration import (
    compute_calibration_metrics,
    compute_selective_risk_coverage,
)
from ai_models.disease_model.utils import compute_metrics
from backend.ai.disease.model import build_disease_model
from backend.ai.disease.model_manager import DISEASE_CLASSES
from backend.ai.disease.preprocessing import assess_image_quality, enhance_low_quality_image, inference_transform

FIELD_MANIFEST_COLUMNS = [
    "sample_id",
    "plant_session_id",
    "crop",
    "disease_or_stress_label",
    "category",            # disease | pest | nutrient | healthy
    "growth_stage",        # seedling | vegetative | flowering | fruiting | maturity
    "expert_verified",     # true | false
    "capture_conditions",  # natural_daylight | low_light | wet_foliage | multi_leaf
    "state_district",      # privacy-preserving district/state only
    "capture_month",       # 1..12
    "image_path",
]

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def validate_field_manifest(manifest_csv: str) -> Dict[str, Any]:
    """Audit field-collected metadata CSV for missing fields, diversity, and expert sign-off."""
    if not os.path.exists(manifest_csv):
        raise FileNotFoundError(f"Field manifest not found: {manifest_csv}")

    with open(manifest_csv, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames or []
        missing_cols = [c for c in FIELD_MANIFEST_COLUMNS if c not in header]
        if missing_cols:
            raise ValueError(f"Field manifest missing required columns: {missing_cols}")

        rows = list(reader)

    crops: Counter = Counter()
    categories: Counter = Counter()
    conditions: Counter = Counter()
    districts: Counter = Counter()
    sessions = set()
    verified_count = 0
    missing_images: List[str] = []
    manifest_dir = os.path.dirname(os.path.abspath(manifest_csv))

    for r in rows:
        crops[r["crop"].strip()] += 1
        categories[r["category"].strip().lower()] += 1
        conditions[r["capture_conditions"].strip().lower()] += 1
        districts[r["state_district"].strip()] += 1
        sessions.add(r["plant_session_id"].strip())
        if str(r["expert_verified"]).strip().lower() in {"1", "true", "yes"}:
            verified_count += 1
        img_rel = r["image_path"].strip()
        img_abs = img_rel if os.path.isabs(img_rel) else os.path.join(manifest_dir, img_rel)
        if not os.path.exists(img_abs):
            missing_images.append(img_rel)

    total = len(rows)
    return {
        "manifest_path": manifest_csv,
        "total_samples": total,
        "unique_plant_sessions": len(sessions),
        "expert_verified_count": verified_count,
        "expert_verified_rate": round(verified_count / max(1, total), 4),
        "crop_distribution": dict(crops),
        "category_distribution": dict(categories),
        "capture_conditions": dict(conditions),
        "district_coverage": dict(districts),
        "missing_image_paths_count": len(missing_images),
        "missing_image_samples": missing_images[:10],
    }


def evaluate_external_validation(
    checkpoint_path: str,
    external_data_dir: str,
    confidence_threshold: float = 0.65,
    margin_threshold: float = 0.15,
    output_path: Optional[str] = "./ai_models/saved_models/external_validation_report.json",
) -> Dict[str, Any]:
    """
    Benchmark a checkpoint on an unseen external dataset directory (<Class_Folder>/<img.jpg>).
    Splits samples into:
      - In-catalog known classes -> accuracy, Macro-F1, ECE, selective accuracy/coverage
      - Unknown/unseen classes -> OOD UNCERTAIN rejection rate
    """
    if not os.path.exists(checkpoint_path):
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")
    if not os.path.isdir(external_data_dir):
        raise FileNotFoundError(f"External test directory not found: {external_data_dir}")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ckpt = torch.load(checkpoint_path, map_location=device, weights_only=False)
    arch = ckpt.get("architecture", "auto") if isinstance(ckpt, dict) else "auto"
    state_dict = ckpt.get("state_dict", ckpt) if isinstance(ckpt, dict) else ckpt
    classes: List[str] = list(ckpt.get("classes", DISEASE_CLASSES)) if isinstance(ckpt, dict) else list(DISEASE_CLASSES)
    temperature = max(0.05, float(ckpt.get("temperature", 1.0))) if isinstance(ckpt, dict) else 1.0

    model = build_disease_model(num_classes=len(classes), pretrained=False, architecture=arch, state_dict=state_dict)
    if any(k.startswith("backbone.") for k in state_dict.keys()):
        model.load_state_dict(state_dict)
    else:
        model.backbone.load_state_dict(state_dict)
    model.to(device).eval()

    class_to_idx = {c: i for i, c in enumerate(classes)}

    known_logits: List[torch.Tensor] = []
    known_targets: List[int] = []
    known_preds: List[int] = []
    known_accepted_mask: List[bool] = []
    unknown_total = 0
    unknown_rejected = 0
    latencies_ms: List[float] = []

    for folder in sorted(os.listdir(external_data_dir)):
        folder_path = os.path.join(external_data_dir, folder)
        if not os.path.isdir(folder_path):
            continue
        is_known = folder in class_to_idx

        for fname in sorted(os.listdir(folder_path)):
            if os.path.splitext(fname)[1].lower() not in IMAGE_EXTS:
                continue
            fpath = os.path.join(folder_path, fname)
            with Image.open(fpath) as raw_img:
                enh_img, meta = enhance_low_quality_image(raw_img)
                quality = assess_image_quality(raw_img, enhancement_meta=meta)
                tensor = inference_transform(enh_img).unsqueeze(0).to(device)

            t0 = time.perf_counter()
            with torch.inference_mode():
                logits = model(tensor)[0].detach().cpu()
                probs = F.softmax(logits / temperature, dim=-1)
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

            top2 = torch.topk(probs, k=min(2, len(classes)))
            conf = float(top2.values[0].item())
            margin = float(conf - (top2.values[1].item() if len(top2.values) > 1 else 0.0))
            pred_idx = int(top2.indices[0].item())

            accepted = (
                quality["quality_passed"]
                and conf >= confidence_threshold
                and margin >= margin_threshold
            )

            if is_known:
                known_logits.append(logits)
                known_targets.append(class_to_idx[folder])
                known_preds.append(pred_idx)
                known_accepted_mask.append(accepted)
            else:
                unknown_total += 1
                if not accepted:
                    unknown_rejected += 1

    known_metrics: Dict[str, Any] = {"total_known_samples": len(known_targets)}
    if known_targets:
        logits_t = torch.stack(known_logits, dim=0)
        targets_t = torch.tensor(known_targets, dtype=torch.long)
        base_m = compute_metrics(known_targets, known_preds, classes)
        cal_m = compute_calibration_metrics(logits_t, targets_t, temperature=temperature)
        sel_curve = compute_selective_risk_coverage(logits_t, targets_t, temperature=temperature)
        acc_count = sum(1 for a in known_accepted_mask if a)
        sel_correct = sum(
            1 for p, y, a in zip(known_preds, known_targets, known_accepted_mask) if a and p == y
        )
        known_metrics.update({
            "raw_accuracy": base_m["accuracy"],
            "macro_f1": base_m["macro_f1"],
            "ece": cal_m["ece"],
            "brier_score": cal_m["brier_score"],
            "gated_coverage": round(acc_count / len(known_targets), 4),
            "gated_accuracy": round(sel_correct / acc_count, 4) if acc_count > 0 else 0.0,
            "selective_risk_coverage": sel_curve,
        })

    report = {
        "checkpoint_path": checkpoint_path,
        "external_data_dir": external_data_dir,
        "temperature_applied": temperature,
        "confidence_threshold": confidence_threshold,
        "margin_threshold": margin_threshold,
        "avg_inference_ms": round(sum(latencies_ms) / max(1, len(latencies_ms)), 3),
        "known_class_evaluation": known_metrics,
        "unknown_ood_evaluation": {
            "total_unknown_samples": unknown_total,
            "rejected_as_uncertain_count": unknown_rejected,
            "ood_rejection_rate": round(unknown_rejected / unknown_total, 4) if unknown_total > 0 else None,
        },
    }

    if output_path:
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)

    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CropPulse External & Field Validation")
    parser.add_argument("--checkpoint", default="./ai_models/disease_model/disease_model.pth")
    parser.add_argument("--data-dir", default="")
    parser.add_argument("--manifest", default="")
    args = parser.parse_args()

    if args.manifest:
        print(json.dumps(validate_field_manifest(args.manifest), indent=2))
    elif args.data_dir:
        print(json.dumps(evaluate_external_validation(args.checkpoint, args.data_dir), indent=2))
    else:
        print("Specify --data-dir <external_folder> or --manifest <field_validation_manifest.csv>.")
