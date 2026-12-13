"""
CropPulse – PyTorch Disease Preprocessing, Low-Quality Restoration & TTA Pipeline
Automatically restores low-resolution, dim/shadowed, color-cast, or softly focused
mobile field photos (Lanczos upscaling, gray-world color balance, LAB CLAHE lighting
normalization, and bilateral edge sharpening) and builds multi-crop TTA views for
more reliable field inference while gating unrecoverable smear or non-leaf uploads.
"""

import io
from typing import Tuple, Dict, Any, Optional, List
import cv2
import numpy as np
from PIL import Image
import torch
import torchvision.transforms as T


IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]

# Quality thresholds (assessed both raw and post-restoration)
BLUR_LAPLACIAN_THRESHOLD = 22.0
RECOVERABLE_BLUR_MIN = 8.0
MIN_FOLIAGE_RATIO = 0.05
MIN_TARGET_SIDE = 224

inference_transform = T.Compose([
    T.Resize((224, 224), interpolation=T.InterpolationMode.BICUBIC),
    T.ToTensor(),
    T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
])

training_transform = T.Compose([
    T.RandomResizedCrop(224, scale=(0.75, 1.0)),
    T.RandomHorizontalFlip(),
    T.RandomVerticalFlip(),
    T.RandomRotation(15),
    T.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.25),
    T.ToTensor(),
    T.Normalize(mean=IMAGENET_MEAN, std=IMAGENET_STD),
])


def _measure_image_stats(pil_image: Image.Image) -> Dict[str, float]:
    rgb = np.array(pil_image.convert("RGB"))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)

    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))
    contrast_std = float(np.std(gray))

    # Plant foliage hues in OpenCV HSV (H in [0, 180]):
    # Covers healthy greens plus yellowing/brown/rust leaf lesions (H: 10..95, S >= 25, V >= 25)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    foliage_mask = (h >= 10) & (h <= 95) & (s >= 25) & (v >= 25)
    foliage_ratio = float(np.mean(foliage_mask))

    return {
        "laplacian_var": laplacian_var,
        "brightness": brightness,
        "contrast_std": contrast_std,
        "foliage_ratio": foliage_ratio,
    }


def _apply_mild_gray_world_wb(arr: np.ndarray) -> np.ndarray:
    """Apply gentle 50%-blended gray-world white balance for dim/shaded mobile color casts."""
    f = arr.astype(np.float32)
    means = np.mean(f, axis=(0, 1))
    gray_mean = float(np.mean(means))
    if np.min(means) < 1.0:
        return arr
    scales = np.clip(gray_mean / means, 0.80, 1.25)
    balanced = np.clip(f * scales, 0, 255)
    blended = np.clip(0.5 * f + 0.5 * balanced, 0, 255).astype(np.uint8)
    return blended


def enhance_low_quality_image(pil_image: Image.Image) -> Tuple[Image.Image, Dict[str, Any]]:
    """
    Restore recoverable low-quality mobile photos (low resolution, dim/shadowed lighting,
    low contrast, color casts, or mild focus softness) while leaving crisp photos untouched.
    """
    rgb_pil = pil_image.convert("RGB")
    orig_w, orig_h = rgb_pil.size
    raw_stats = _measure_image_stats(rgb_pil)
    steps: List[str] = []

    working = rgb_pil
    # 1. Upscale low-resolution crops/thumbnails smoothly before tensor resize
    if min(orig_w, orig_h) < MIN_TARGET_SIDE:
        scale = MIN_TARGET_SIDE / float(max(1, min(orig_w, orig_h)))
        new_w = max(MIN_TARGET_SIDE, int(round(orig_w * scale)))
        new_h = max(MIN_TARGET_SIDE, int(round(orig_h * scale)))
        working = working.resize((new_w, new_h), Image.Resampling.LANCZOS)
        steps.append("resolution_upscale")

    arr = np.array(working)
    is_uniform = raw_stats["contrast_std"] < 1.5

    # 2. Illumination, white balance & contrast restoration for dim or shadowed field shots
    # Skip color-space boost if bright non-foliage upload to avoid LAB gamut-clipping hue shifts
    has_foliage_or_dark = raw_stats["foliage_ratio"] >= MIN_FOLIAGE_RATIO or raw_stats["brightness"] < 30.0
    if not is_uniform and has_foliage_or_dark and (
        (15.0 <= raw_stats["brightness"] < 92.0) or raw_stats["contrast_std"] < 36.0
    ):
        arr = _apply_mild_gray_world_wb(arr)
        lab = cv2.cvtColor(arr, cv2.COLOR_RGB2LAB)
        l_chan, a_chan, b_chan = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
        l_eq = clahe.apply(l_chan)
        arr = cv2.cvtColor(cv2.merge((l_eq, a_chan, b_chan)), cv2.COLOR_LAB2RGB)
        steps.append("clahe_lighting")

    # 3. Gentle edge-preserving unsharp mask for softly focused/compressed mobile shots
    # Skip unsharp restoration on severely smeared frames (< RECOVERABLE_BLUR_MIN)
    if not is_uniform and has_foliage_or_dark and RECOVERABLE_BLUR_MIN <= raw_stats["laplacian_var"] < 85.0:
        arr = cv2.bilateralFilter(arr, d=5, sigmaColor=26, sigmaSpace=26)
        blurred = cv2.GaussianBlur(arr, (0, 0), sigmaX=1.1)
        arr = cv2.addWeighted(arr, 1.65, blurred, -0.65, 0)
        steps.append("edge_sharpen")

    enhanced_pil = Image.fromarray(arr)
    enh_stats = _measure_image_stats(enhanced_pil) if steps else raw_stats

    return enhanced_pil, {
        "original_width": orig_w,
        "original_height": orig_h,
        "enhancement_applied": bool(steps),
        "enhancement_steps": steps,
        "raw_stats": raw_stats,
        "enhanced_stats": enh_stats,
    }


def assess_image_quality(
    pil_image: Image.Image,
    enhancement_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Evaluate uploaded image quality for blur, exposure, and plant-foliage presence.
    Accounts for automatic low-quality restoration when assessing recoverability.
    """
    if enhancement_meta is None:
        _, enhancement_meta = enhance_low_quality_image(pil_image)

    raw = enhancement_meta["raw_stats"]
    enh = enhancement_meta["enhanced_stats"]
    steps = enhancement_meta["enhancement_steps"]

    is_uniform = raw["contrast_std"] < 1.5
    # Textured photos whose edge variance remains below threshold even after restoration are unrecoverably blurry
    is_blurry = (not is_uniform) and (enh["laplacian_var"] < BLUR_LAPLACIAN_THRESHOLD)
    is_too_dark = enh["brightness"] < 20.0
    is_overexposed = enh["brightness"] > 245.0
    foliage_ratio = (
        max(raw["foliage_ratio"], enh["foliage_ratio"])
        if raw["brightness"] < 30.0
        else raw["foliage_ratio"]
    )
    is_likely_non_leaf = foliage_ratio < MIN_FOLIAGE_RATIO

    warnings = []
    if is_blurry:
        warnings.append("Photo looks blurry. Hold the camera steady and take a closer daylight picture of one leaf.")
    if is_too_dark:
        warnings.append("Photo is too dark. Take the picture outdoors in natural daylight.")
    elif is_overexposed:
        warnings.append("Photo is too bright from glare. Shade the leaf slightly and retake.")
    if is_likely_non_leaf:
        warnings.append("No clear green or spotted leaf found. Please take a close-up photo of one crop leaf.")

    quality_warning: Optional[str] = " ".join(warnings) if warnings else None
    enhancement_note: Optional[str] = None
    if enhancement_meta["enhancement_applied"] and quality_warning is None:
        enhancement_note = "Photo clarity was automatically boosted before scanning."

    return {
        "width": enhancement_meta["original_width"],
        "height": enhancement_meta["original_height"],
        "laplacian_variance": round(enh["laplacian_var"], 2),
        "raw_laplacian_variance": round(raw["laplacian_var"], 2),
        "brightness": round(enh["brightness"], 2),
        "foliage_ratio": round(foliage_ratio, 4),
        "is_blurry": is_blurry,
        "is_poor_lighting": is_too_dark or is_overexposed,
        "is_likely_non_leaf": is_likely_non_leaf,
        "enhancement_applied": enhancement_meta["enhancement_applied"],
        "enhancement_steps": steps,
        "enhancement_note": enhancement_note,
        "quality_passed": quality_warning is None,
        "quality_warning": quality_warning,
    }


def build_tta_tensors(pil_image: Image.Image) -> List[torch.Tensor]:
    """
    Build 4 complementary Test-Time Augmentation (TTA) tensors for stronger field accuracy:
      1. Full resized leaf view
      2. Horizontal mirror view
      3. 82% center crop (reduces background hand/soil clutter)
      4. Slightly higher-contrast center crop for faint spots
    """
    rgb = pil_image.convert("RGB")
    w, h = rgb.size
    crop_w, crop_h = max(32, int(round(w * 0.82))), max(32, int(round(h * 0.82)))
    left = max(0, (w - crop_w) // 2)
    top = max(0, (h - crop_h) // 2)
    center = rgb.crop((left, top, left + crop_w, top + crop_h))
    flipped = rgb.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    boosted_center = T.functional.adjust_contrast(center, 1.15)

    return [
        inference_transform(rgb),
        inference_transform(flipped),
        inference_transform(center),
        inference_transform(boosted_center),
    ]


def preprocess_image_with_quality(
    image_bytes: bytes,
) -> Tuple[torch.Tensor, Image.Image, Dict[str, Any]]:
    """Decode bytes, enhance low-quality photos, assess quality, and prepare tensor."""
    raw_pil = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    enhanced_pil, meta = enhance_low_quality_image(raw_pil)
    quality = assess_image_quality(raw_pil, enhancement_meta=meta)
    tensor = inference_transform(enhanced_pil)
    return tensor.unsqueeze(0), enhanced_pil, quality


def preprocess_image(image_bytes: bytes, enhance: bool = True) -> Tuple[torch.Tensor, Image.Image]:
    """Decode image bytes, optionally enhance low-quality inputs, resize, and normalize."""
    pil_image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    if enhance:
        pil_image, _ = enhance_low_quality_image(pil_image)
    tensor = inference_transform(pil_image)
    batch_tensor = tensor.unsqueeze(0)
    return batch_tensor, pil_image
