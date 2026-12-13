# Phase 3 — Deep Learning (Crop Disease Detection & Architecture Comparison)

**Goal:** Build, benchmark, and evaluate the central Deep Learning vision component for crop leaf disease classification using transfer learning in PyTorch.

---

## 1. Objectives
1. Audit and standardize the existing leaf image dataset pipeline (`ai_models/disease_model/dataset.py`) with leak-free train/validation/test splits.
2. Retain **EfficientNet-B0** as the baseline model and benchmark it experimentally against **MobileNetV3** and **ResNet50**.
3. Fine-tune the selected architecture and record comprehensive evaluation metrics including per-class performance and inference latency.
4. Export the final production weights and benchmark artifacts.

---

## 2. Experimental Architecture Matrix

| Architecture | Role | Expected Trade-off |
| :--- | :--- | :--- |
| **EfficientNet-B0** | Baseline | Strong accuracy-to-parameter efficiency; already partially integrated |
| **MobileNetV3-Large** | Lightweight Candidate | Lowest CPU inference latency and memory footprint |
| **ResNet50** | Heavyweight Candidate | Deep residual features; higher compute/memory cost |

---

## 3. Detailed Tasks
1. **Dataset Preparation (`ai_models/disease_model/dataset.py`):**
   - Ensure reproducible stratified splitting (`train` / `val` / `test`) with zero duplicate/augmented image leakage across splits.
   - Standardize transforms: resize (`224x224`), ImageNet mean/std normalization, and training-only augmentations (random flips, mild rotation, color jitter).
   - Generate exact class-index mapping (`class_to_idx.json`) aligned with `DISEASE_CLASSES`.
2. **Model Factory (`ai_models/disease_model/model.py`):**
   - Refactor model builder to cleanly instantiate `efficientnet_b0`, `mobilenet_v3_large`, and `resnet50` with a unified classification head (`num_classes`) and backbone freeze/unfreeze schedule.
3. **Training & Fine-Tuning (`ai_models/disease_model/train.py`):**
   - Stage 1: Train classifier head with frozen backbone.
   - Stage 2: Fine-tune upper layers with cosine annealing LR scheduler, early stopping, and label smoothing.
   - Save best checkpoint per architecture cleanly.
4. **Comprehensive Evaluation (`ai_models/disease_model/evaluate.py`):**
   - Evaluate all 3 trained architectures on the identical held-out test set:
     - **Overall Accuracy**
     - **Macro & Weighted Precision, Recall, F1-score**
     - **Confusion Matrix** (38-class or dataset class matrix)
     - **Per-Class Classification Report** (identifying weak classes/confusable pairs)
     - **Average Inference Time (ms/image)** on CPU (single-image & batch) and model size (MB)
   - Save comparison table to `ai_models/saved_models/disease_benchmark.json` and confusion matrix visualization.

---

## 4. Deliverable & Exit Criteria
- Verified, reproducible training and evaluation scripts supporting `efficientnet_b0`, `mobilenet_v3_large`, and `resnet50`.
- Experimental comparison table (`disease_benchmark.json`) justifying final model selection.
- Exported production checkpoint (`ai_models/saved_models/disease_model.pth`) + per-class evaluation report.
