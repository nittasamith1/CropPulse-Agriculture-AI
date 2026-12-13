# Phase 4 — Explainable & Reliable AI (Grad-CAM & Safeguards)

**Goal:** Make the Deep Learning disease detector transparent, trustworthy, and safe under real-world failure modes so uncertain or invalid inputs are never presented as confirmed diagnoses.

---

## 1. Objectives
1. Integrate and validate **Grad-CAM** visual explanations across the selected architecture (`EfficientNet-B0` or best benchmarked model).
2. Implement multi-layered input & prediction reliability checks:
   - Invalid/corrupted file uploads
   - Blurry/low-quality images
   - Unsupported crops / non-leaf (out-of-distribution) images
   - Low-confidence / ambiguous predictions
3. Analyze misclassifications and error patterns from Phase 3's test set.
4. Ensure UI/API outputs clearly separate confirmed predictions from `UNCERTAIN` / `INVALID` states.

---

## 2. Reliability & Safety Pipeline

```text
Uploaded File
   |
   +--> [1. File & Image Validation] -> Reject non-image / oversized / corrupt / min-resolution (< 64x64)
   |
   +--> [2. Quality Check (Blur Detection)] -> Flag severe blur (Laplacian variance threshold)
   |
   +--> [3. Crop / Leaf & OOD Gate] -> Check crop hint match & entropy / OOD leaf heuristics
   |
   +--> [4. PyTorch Inference + Softmax] -> Top-3 predictions + calibrated confidence
   |
   +--> [5. Confidence Gating (< 0.65)] -> Force status = "UNCERTAIN" (never assert confirmed diagnosis or "Healthy")
   |
   +--> [6. Grad-CAM Saliency Overlay] -> Generate visual heatmap on target conv layer
```

---

## 3. Detailed Tasks
1. **Grad-CAM Refactoring (`backend/ai/disease/explainability.py`):**
   - Support target convolutional layer selection dynamically per architecture (`efficientnet_b0`, `mobilenet_v3_large`, `resnet50`).
   - Verify hook cleanup (`remove()`) to prevent memory leaks across repeated API requests.
   - Return clean overlay image (PNG/base64 URI) and localization metadata.
2. **Input Quality & Validation (`backend/ai/disease/preprocessing.py` & `backend/utils/validators.py`):**
   - Enforce magic-byte verification (JPEG/PNG/WEBP), max upload size, and minimum resolution.
   - Add **blur detection** via OpenCV Laplacian variance (`cv2.Laplacian(gray, cv2.CV_64F).var()`); surface actionable warning (`"Image appears blurry — please retake a clear, focused leaf photo"`).
   - Add **green/foliage sanity & entropy checks** (or OOD energy/margin score) to flag obvious non-leaf uploads (e.g., blank walls, random objects) as `UNSUPPORTED_OR_INVALID` or `UNCERTAIN`.
3. **Confidence & Crop-Mismatch Handling (`backend/ai/disease/predictor.py`):**
   - Enforce strict confidence gating (`confidence < threshold` → `UNCERTAIN`, `is_healthy = False`).
   - Check top-1 vs. top-2 margin (e.g., if `top1 - top2 < 0.15`, mark `AMBIGUOUS` / `UNCERTAIN` even if near threshold).
   - Validate user-selected `crop_hint` against predicted crop; warn if user selected e.g. `Tomato` while model predicts `Potato` or `Apple`.
4. **Error Analysis (`ai_models/disease_model/error_analysis.py`):**
   - Inspect top confused class pairs and Grad-CAM overlays on misclassified validation samples; document findings.

---

## 4. Deliverable & Exit Criteria
- Hardened `DiseasePredictor` returning structured status (`DISEASE_DETECTED`, `HEALTHY`, `UNCERTAIN`, `QUALITY_WARNING`, `INVALID_INPUT`).
- Verified Grad-CAM generation with zero hook/memory leaks.
- Dedicated reliability test suite (`tests/test_disease_reliability.py`) testing blurry images, solid colors/non-leaf images, corrupt bytes, and low-confidence inputs.
