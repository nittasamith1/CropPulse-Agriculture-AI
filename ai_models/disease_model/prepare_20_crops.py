"""
CropPulse – 20-Crop Dataset Readiness Checker & Non-Target Crop Filter
Validates `datasets/disease/dataset/` against the exact 20 CropPulse crops:
Paddy, Maize, Groundnut, Cotton, Chilli, Sugarcane, Banana, Mango, Tobacco,
Pulses, Red Gram, Soybean, Turmeric, Jowar, Black Gram, Green Gram,
Sunflower, Tomato, Onion, Sesame (Til).

Usage:
  python -m ai_models.disease_model.prepare_20_crops --check
  python -m ai_models.disease_model.prepare_20_crops --prune-non-target
"""

import argparse
import os
import shutil
import sys
from collections import defaultdict
from typing import Dict, List, Tuple

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from backend.ai.crop_catalog import (
    TARGET_CROP_NAMES,
    extract_raw_crop_name,
    normalize_target_crop,
)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def _scan_class_folders(data_dir: str) -> List[Tuple[str, str, int]]:
    """Return list of (folder_path, class_folder_name, image_count)."""
    if not os.path.isdir(data_dir):
        return []

    search_roots = []
    train_sub = os.path.join(data_dir, "train")
    if os.path.isdir(train_sub):
        for split_name in ("train", "val", "test"):
            split_dir = os.path.join(data_dir, split_name)
            if os.path.isdir(split_dir):
                search_roots.append(split_dir)
    else:
        search_roots.append(data_dir)

    found: List[Tuple[str, str, int]] = []
    for root in search_roots:
        for entry in sorted(os.listdir(root)):
            cls_dir = os.path.join(root, entry)
            if not os.path.isdir(cls_dir):
                continue
            count = sum(
                1
                for fname in os.listdir(cls_dir)
                if os.path.splitext(fname)[1].lower() in IMAGE_EXTS
            )
            found.append((cls_dir, entry, count))
    return found


def inspect_20_crop_dataset(data_dir: str = "./datasets/disease/dataset") -> Dict[str, object]:
    """Audit dataset coverage across the 20 CropPulse crops and identify non-target folders."""
    folders = _scan_class_folders(data_dir)
    per_crop_classes: Dict[str, List[Tuple[str, int]]] = defaultdict(list)
    non_target_folders: List[Tuple[str, str, int]] = []

    for cls_path, cls_name, count in folders:
        crop_canonical = normalize_target_crop(extract_raw_crop_name(cls_name))
        if crop_canonical is None:
            non_target_folders.append((cls_path, cls_name, count))
        else:
            per_crop_classes[crop_canonical].append((cls_name, count))

    missing_crops = [c for c in TARGET_CROP_NAMES if c not in per_crop_classes]
    covered_crops = [c for c in TARGET_CROP_NAMES if c in per_crop_classes]

    return {
        "data_dir": data_dir,
        "exists": os.path.isdir(data_dir),
        "covered_crops": covered_crops,
        "missing_crops": missing_crops,
        "per_crop_classes": dict(per_crop_classes),
        "non_target_folders": non_target_folders,
    }


def prune_non_target_crops(data_dir: str = "./datasets/disease/dataset") -> int:
    """Delete class directories belonging to crops outside the 20 CropPulse crops."""
    report = inspect_20_crop_dataset(data_dir)
    removed = 0
    for cls_path, cls_name, _ in report["non_target_folders"]:  # type: ignore[attr-defined]
        if os.path.isdir(cls_path):
            shutil.rmtree(cls_path)
            print(f"Removed non-target class folder: {cls_name}")
            removed += 1
    return removed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inspect/Filter CropPulse 20-Crop Dataset")
    parser.add_argument("--data-dir", default="./datasets/disease/dataset")
    parser.add_argument("--check", action="store_true", help="Print 20-crop dataset readiness report")
    parser.add_argument(
        "--prune-non-target",
        action="store_true",
        help="Remove class folders outside the 20 target crops before training",
    )
    args = parser.parse_args()

    if args.prune_non_target:
        removed_count = prune_non_target_crops(args.data_dir)
        print(f"Pruned {removed_count} non-target class folders.")

    summary = inspect_20_crop_dataset(args.data_dir)
    print(f"\nCropPulse 20-Crop Dataset Audit ({summary['data_dir']})")
    print(f"Directory exists: {summary['exists']}")
    print(f"Covered target crops ({len(summary['covered_crops'])}/20): {summary['covered_crops']}")
    print(f"Missing target crops ({len(summary['missing_crops'])}/20): {summary['missing_crops']}")
    if summary["non_target_folders"]:
        names = [x[1] for x in summary["non_target_folders"]]
        print(f"Non-target folders present ({len(names)}): {names}")
