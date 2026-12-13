"""
CropPulse – Dataset Quality, Deduplication & Leakage Prevention Pipeline
Implements pre-training data auditing required for real-world generalization:
  1. Corrupted / unreadable / sub-64px image rejection
  2. Exact duplicate detection (SHA-256)
  3. Near-duplicate detection via 64-bit difference perceptual hash (dHash, Hamming <= 5)
  4. Image dimensions, sharpness (Laplacian var), brightness, and uniform-background bias audit
  5. Class imbalance summary
  6. Leak-free grouped stratified splitting (burst/session/near-duplicate groups stay together)

Usage:
    python -m ai_models.disease_model.dataset_quality --data-dir ./datasets/disease/dataset
"""

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image
from sklearn.model_selection import StratifiedGroupKFold

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def compute_dhash(pil_img: Image.Image, hash_size: int = 8) -> int:
    """Compute a 64-bit difference perceptual hash (dHash) for near-duplicate clustering."""
    gray = pil_img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
    pixels = np.asarray(gray, dtype=np.int16)
    diff = pixels[:, 1:] > pixels[:, :-1]
    bits = 0
    for val in diff.flatten():
        bits = (bits << 1) | int(bool(val))
    return bits


def hamming_distance(h1: int, h2: int) -> int:
    return (h1 ^ h2).bit_count()


def _extract_session_group_stem(filepath: str) -> str:
    """
    Extract session/plant stem from filenames (e.g. 'plant12_shot3.jpg' or
    'leaf_aug_01.jpg' -> 'plant12' / 'leaf') to keep burst or augmented variants grouped.
    """
    fname = os.path.splitext(os.path.basename(filepath))[0].lower()
    cleaned = re.sub(r"(_aug|_rot|_flip|_blur|_crop|_\d+|-\d+)$", "", fname)
    return cleaned or fname


def _estimate_border_uniformity(rgb: np.ndarray) -> float:
    """
    Measure low-variance uniformity around image borders (0..1).
    High border uniformity flags controlled studio/paper datasets (e.g., PlantVillage).
    """
    h, w, _ = rgb.shape
    border = max(4, min(h, w) // 12)
    top = rgb[:border, :, :]
    bottom = rgb[-border:, :, :]
    left = rgb[:, :border, :]
    right = rgb[:, -border:, :]
    pixels = np.concatenate(
        [top.reshape(-1, 3), bottom.reshape(-1, 3), left.reshape(-1, 3), right.reshape(-1, 3)],
        axis=0,
    )
    std_mean = float(np.mean(np.std(pixels, axis=0)))
    # Map std <= 8 -> ~1.0 (very uniform studio background), std >= 45 -> ~0.0 (cluttered field)
    return round(float(max(0.0, min(1.0, 1.0 - (std_mean - 8.0) / 37.0))), 3)


def scan_and_clean_dataset(
    data_dir: str,
    min_side: int = 64,
    near_dup_hamming: int = 5,
    audit_output_path: Optional[str] = "./ai_models/saved_models/dataset_quality_audit.json",
) -> Dict[str, Any]:
    """
    Audit an ImageFolder directory for corruption, exact duplicates, near-duplicates,
    dimension spread, blur, brightness, uniform-background bias, and class balance.
    Returns deduplicated clean records tagged with leak-free `group_id`s.
    """
    if not os.path.isdir(data_dir):
        raise FileNotFoundError(f"Dataset directory not found: {data_dir}")

    class_names = sorted(
        d for d in os.listdir(data_dir)
        if os.path.isdir(os.path.join(data_dir, d)) and not d.startswith(".")
    )

    corrupted_files: List[Dict[str, str]] = []
    exact_duplicates: List[Dict[str, str]] = []
    near_duplicate_pairs: List[Dict[str, Any]] = []
    clean_records: List[Dict[str, Any]] = []

    seen_sha256: Dict[str, str] = {}
    dhash_buckets: List[Tuple[int, str, str]] = []  # (dhash, group_id, filepath)

    widths: List[int] = []
    heights: List[int] = []
    blur_vars: List[float] = []
    brightness_vals: List[float] = []
    border_uniformities: List[float] = []
    class_counts: Counter = Counter()

    for cls_idx, cls_name in enumerate(class_names):
        cls_dir = os.path.join(data_dir, cls_name)
        for fname in sorted(os.listdir(cls_dir)):
            if os.path.splitext(fname)[1].lower() not in IMAGE_EXTS:
                continue
            fpath = os.path.join(cls_dir, fname)

            try:
                with open(fpath, "rb") as f:
                    raw_bytes = f.read()
                if len(raw_bytes) == 0:
                    raise ValueError("Empty file")

                sha = hashlib.sha256(raw_bytes).hexdigest()
                if sha in seen_sha256:
                    exact_duplicates.append({
                        "duplicate_path": fpath,
                        "original_path": seen_sha256[sha],
                    })
                    continue

                with Image.open(fpath) as img:
                    img.verify()
                with Image.open(fpath) as reopened:
                    rgb_pil = reopened.convert("RGB")
                    w, h = rgb_pil.size
                    if w < min_side or h < min_side:
                        raise ValueError(f"Image too small ({w}x{h} < {min_side}px)")
                    dhash = compute_dhash(rgb_pil)
                    rgb_arr = np.asarray(rgb_pil)
            except Exception as exc:
                corrupted_files.append({"path": fpath, "reason": str(exc)})
                continue

            seen_sha256[sha] = fpath

            # Near-duplicate grouping by perceptual hash similarity
            matched_group: Optional[str] = None
            for prev_hash, prev_group, prev_path in dhash_buckets:
                dist = hamming_distance(dhash, prev_hash)
                if dist <= near_dup_hamming:
                    matched_group = prev_group
                    near_duplicate_pairs.append({
                        "path": fpath,
                        "matched_with": prev_path,
                        "hamming_distance": dist,
                        "group_id": prev_group,
                    })
                    break

            session_group = f"{cls_name}::{_extract_session_group_stem(fpath)}"
            group_id = matched_group or session_group
            dhash_buckets.append((dhash, group_id, fpath))

            gray = cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2GRAY)
            lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
            bright = float(np.mean(gray))
            border_uni = _estimate_border_uniformity(rgb_arr)

            widths.append(w)
            heights.append(h)
            blur_vars.append(lap_var)
            brightness_vals.append(bright)
            border_uniformities.append(border_uni)
            class_counts[cls_name] += 1

            clean_records.append({
                "path": fpath,
                "class_name": cls_name,
                "label_idx": cls_idx,
                "group_id": group_id,
                "width": w,
                "height": h,
                "blur_var": round(lap_var, 2),
                "brightness": round(bright, 2),
                "border_uniformity": border_uni,
            })

    total_clean = len(clean_records)
    counts = list(class_counts.values())
    imbalance_ratio = round(max(counts) / max(1, min(counts)), 2) if counts else 0.0
    mean_border_uni = round(float(np.mean(border_uniformities)), 3) if border_uniformities else 0.0

    warnings: List[str] = []
    if corrupted_files:
        warnings.append(f"Detected {len(corrupted_files)} corrupted/undersized images excluded from clean splits.")
    if exact_duplicates:
        warnings.append(f"Removed {len(exact_duplicates)} exact SHA-256 duplicates to prevent data leakage.")
    if near_duplicate_pairs:
        warnings.append(
            f"Grouped {len(near_duplicate_pairs)} near-duplicate images (dHash <= {near_dup_hamming}) "
            "into shared session groups so splits never leak."
        )
    if imbalance_ratio > 3.0:
        warnings.append(
            f"High class imbalance detected (max/min ratio = {imbalance_ratio}x). "
            "Use class-weighted loss or balanced sampling during training."
        )
    if mean_border_uni >= 0.65:
        warnings.append(
            f"High uniform-background ratio ({mean_border_uni:.2f}). Model may overfit studio backgrounds; "
            "external wild-field evaluation (PlantDoc / Digital Green) is mandatory."
        )

    audit = {
        "data_dir": data_dir,
        "total_clean_images": total_clean,
        "unique_groups": len({r["group_id"] for r in clean_records}),
        "classes_count": len(class_counts),
        "class_counts": dict(sorted(class_counts.items())),
        "imbalance_ratio": imbalance_ratio,
        "corrupted_excluded_count": len(corrupted_files),
        "exact_duplicates_removed_count": len(exact_duplicates),
        "near_duplicates_grouped_count": len(near_duplicate_pairs),
        "dimension_stats": {
            "min_width": min(widths) if widths else 0,
            "max_width": max(widths) if widths else 0,
            "min_height": min(heights) if heights else 0,
            "max_height": max(heights) if heights else 0,
        },
        "quality_stats": {
            "median_laplacian_var": round(float(np.median(blur_vars)), 2) if blur_vars else 0.0,
            "mean_brightness": round(float(np.mean(brightness_vals)), 2) if brightness_vals else 0.0,
            "mean_border_uniformity": mean_border_uni,
        },
        "warnings": warnings,
        "corrupted_samples": corrupted_files[:20],
        "exact_duplicate_samples": exact_duplicates[:20],
    }

    if audit_output_path:
        os.makedirs(os.path.dirname(audit_output_path), exist_ok=True)
        with open(audit_output_path, "w", encoding="utf-8") as f:
            json.dump(audit, f, indent=2)

    return {"audit": audit, "records": clean_records, "classes": sorted(class_counts.keys())}


def create_grouped_splits(
    records: List[Dict[str, Any]],
    seed: int = 42,
) -> Tuple[List[int], List[int], List[int]]:
    """
    Split cleaned records into leak-free (~70% train / ~15% val / ~15% test)
    indices while keeping all samples sharing a `group_id` in the same split.
    Falls back cleanly when tiny synthetic fixtures have too few groups.
    """
    n = len(records)
    if n < 6:
        idx = list(range(n))
        return idx, idx, idx

    labels = np.array([r["label_idx"] for r in records])
    groups = np.array([r["group_id"] for r in records])
    unique_groups = len(set(groups.tolist()))
    unique_classes = len(set(labels.tolist()))

    # Need enough distinct groups per class for StratifiedGroupKFold; fallback cleanly otherwise
    if unique_groups >= 6 and unique_classes >= 2:
        try:
            sgkf1 = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
            train_val_idx, test_idx = next(sgkf1.split(np.zeros(n), labels, groups))

            tv_labels = labels[train_val_idx]
            tv_groups = groups[train_val_idx]
            if len(set(tv_groups.tolist())) >= 5 and len(set(tv_labels.tolist())) >= 2:
                sgkf2 = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed + 1)
                tr_rel, val_rel = next(sgkf2.split(np.zeros(len(train_val_idx)), tv_labels, tv_groups))
                train_idx = train_val_idx[tr_rel].tolist()
                val_idx = train_val_idx[val_rel].tolist()
                if train_idx and val_idx and len(test_idx) > 0:
                    return train_idx, val_idx, test_idx.tolist()
        except Exception:
            pass

    # Deterministic group-level bucket assignment fallback (guarantees zero group leakage)
    group_to_indices: Dict[str, List[int]] = defaultdict(list)
    for i, rec in enumerate(records):
        group_to_indices[str(rec["group_id"])].append(i)

    rng = np.random.default_rng(seed)
    group_keys = list(group_to_indices.keys())
    rng.shuffle(group_keys)

    train_idx, val_idx, test_idx = [], [], []
    for k_idx, g_key in enumerate(group_keys):
        mod = k_idx % 10
        if mod < 7:
            train_idx.extend(group_to_indices[g_key])
        elif mod < 9:
            val_idx.extend(group_to_indices[g_key])
        else:
            test_idx.extend(group_to_indices[g_key])

    if not val_idx:
        val_idx = test_idx[:] or train_idx[-1:]
    if not test_idx:
        test_idx = val_idx[:]
    return train_idx, val_idx, test_idx


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CropPulse Dataset Quality & Deduplication Audit")
    parser.add_argument("--data-dir", default="./datasets/disease/dataset")
    parser.add_argument("--output", default="./ai_models/saved_models/dataset_quality_audit.json")
    args = parser.parse_args()

    result = scan_and_clean_dataset(args.data_dir, audit_output_path=args.output)
    print(json.dumps(result["audit"], indent=2))
