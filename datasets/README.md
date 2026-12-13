# CropPulse — Dataset Inventory & Validation Card

This document records the exact datasets, provenance, licenses, features, target labels, and documented limitations for all four AI pillars of CropPulse.

---

## 1. Machine Learning — Crop Disease Risk Prediction
- **File:** `datasets/risk/agridatavalue_vine_disease_risk.csv`
- **Source:** **AgriDataValue — Environmental Data for Powdery Mildew, Downy Mildew** (EU Horizon Europe Grant 101086461), Zenodo DOI: `10.5281/zenodo.14989522`
- **License:** `CC-BY-4.0`
- **Records:** **1,511** real daily IoT field observations collected across 5 seasons (`2020-02-26` to `2024-04-28`). *(Note: synthetic Gaussian-Copula and Gaussian-noised variants shipped in the original Zenodo archive were explicitly excluded; only original field sensor files are included here.)*
- **Available Features:**
  - `date`, `month` (seasonal calendar index)
  - `crop_type` (`Grapevine` — single crop)
  - `temperature`, `temp_min`, `temp_max` (°C)
  - `humidity`, `hum_min`, `hum_max` (%)
  - `rainfall` (pluviometer reading)
- **Target Labels (Observed Field Pathology):**
  - Binary indicator `disease_present`: `0` = No pathogen detected (**1,297** days, 85.8%), `1` = Active fungal pathogen(s) detected (**214** days, 14.2%, comprising `downy_mildew`, `powdery_mildew`, `botrytis`, `erysiphe`).
  - `active_disease_count`: `0` (1,297), `1` (10), `2` (184), `3` (20).
- **Documented Limitations (Critical Honesty Note):**
  1. This dataset records **Grapevine** observations only; it does **not** include multi-crop labels, `soil_ph`, or explicit `crop_growth_stage`.
  2. Class distribution is imbalanced (14.2% positive disease days), and only 20 rows exhibit 3 simultaneous pathogens.
  3. **Design Decision:** Rather than fabricating synthetic `soil_ph` or multi-crop disease labels, Phase 2 trains a calibrated binary/probability-tiered classifier (`Low` / `Medium` / `High` risk derived from predicted $P(\text{disease})$) using only the genuinely observed environmental features (`temperature`, `temp_min`, `temp_max`, `humidity`, `hum_min`, `hum_max`, `rainfall`, `month`), and explicitly documents its Grapevine/viticulture scope in the API and UI.

---

## 2. Deep Learning — Leaf Disease Detection (Priority 1–4 Indian Crop Strategy)
- **Approved Priority 1–4 Crops (`backend/ai/crop_catalog.py`):** **Paddy (Rice)**, **Maize**, **Tomato**, and **Chilli**. Additional crops are kept out of confident prediction until verified labeled field data is available.
- **Combined Multi-Source Dataset Architecture:**
  - **Training + Grouped Validation:** `PlantVillage` (baseline lab anchor for Maize/Tomato) + **ICAR AIKosh** (real Indian field Rice & Maize diseases/pests) + curated raw-only **Chilli** field images.
  - **Independent External Benchmarking (Never Mixed Into Training):** **PlantDoc** (natural wild backgrounds) + **Digital Green** (`DigiGreen/Crop_Disease_Images`, Indian smallholder expert annotations including pests & nutrient stress) + local expert-verified field photos (`field_validation_manifest.csv`).
- **Pre-Training Quality, Deduplication & Calibration Commands:**
  1. Audit corruption, exact SHA-256 duplicates, dHash near-duplicates, background bias, and class balance:
     ```powershell
     .\.venv\Scripts\python.exe -m ai_models.disease_model.dataset_quality --data-dir .\datasets\disease\dataset
     ```
  2. Prune stray non-priority crop folders before training:
     ```powershell
     .\.venv\Scripts\python.exe -m ai_models.disease_model.prepare_20_crops --check --prune-non-target
     ```
  3. Train with grouped leak-free splits, low-quality mobile augmentations, and automatic Temperature Scaling calibration:
     ```powershell
     .\.venv\Scripts\python.exe ai_models\disease_model\train.py --arch efficientnet_b0 --epochs 15 --strict-20-crops --deploy
     ```
  4. Evaluate external field generalization, ECE, selective accuracy/coverage, and unknown-class OOD rejection:
     ```powershell
     .\.venv\Scripts\python.exe -m ai_models.disease_model.field_validation --data-dir .\datasets\disease\external_test
     ```
- **Low-Quality Photo Robustness:** Inference ([preprocessing.py](file:///c:/Users/NITTA%20SAMITH/Downloads/SKILLS%20Notes%20and%20Projects/Projects/CropPulse/backend/ai/disease/preprocessing.py)) automatically upscales low-resolution inputs (`LANCZOS`), applies LAB CLAHE luminance restoration for dim lighting, and sharpens softly focused mobile shots, while gating unrecoverably smeared blur, extreme glare/darkness, non-foliage photos, high-entropy OOD samples, or untrained crops safely as `UNCERTAIN`.

---

## 3. NLP — Farmer Query Intent Classification
- **File:** `datasets/nlp/farmer_queries.csv`
- **Source:** Manually curated and reviewed CropPulse agricultural intent dataset (`350` unique English farmer queries).
- **Intent Classes (70 queries per class, balanced):**
  1. `disease_identification` (70)
  2. `treatment_information` (70)
  3. `disease_prevention` (70)
  4. `irrigation_information` (70)
  5. `general_agricultural_information` (70)
- **Limitations:** Covers English-language queries only; multilingual NLP is outside the current scope and will not be claimed unless implemented and evaluated.

---

## 4. RAG — Agricultural Extension Knowledge Base
- **Directory:** `knowledge_base/` + `knowledge_base/manifest.json`
- **Sources:** Verified university agricultural extension guidelines synthesized from **University of Minnesota Extension**, **UC IPM**, **Penn State Extension**, **UF/IFAS Extension (EDIS PP362, PP353, PP109, VH056)**, and **University of Missouri Extension**.
- **Scope:** Tomato, Potato, Pepper, Squash, Grape, Apple, Corn foliar disease identification, cultural controls, sanitation, irrigation hygiene, and soil pH resilience principles.
