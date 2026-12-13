# Phase 2 — Data Analysis & Machine Learning (Crop Disease Risk Prediction)

**Goal:** Replace the legacy rule-based heuristic `CropRiskEngine` with an experimentally evaluated, supervised Machine Learning model predicting environmental crop disease risk (`Low`, `Medium`, `High`).

---

## 1. Objectives
1. Perform thorough Exploratory Data Analysis (EDA) on the structured agricultural disease-risk dataset.
2. Handle missing values, categorical encoding (`crop_type`, `crop_growth_stage`), feature scaling, and class imbalance without data leakage.
3. Train and benchmark three algorithms: **Logistic Regression**, **Random Forest**, and **XGBoost**.
4. Select the best-performing model using cross-validation and held-out test metrics.
5. Export the reproducible preprocessing + model pipeline and evaluation artifacts.

---

## 2. Model Specifications

### 2.1 Input Features
| Feature | Type | Notes |
| :--- | :--- | :--- |
| `crop_type` | Categorical | One-hot / target-encoded via scikit-learn `ColumnTransformer` |
| `temperature` | Numeric (°C) | Ambient temperature |
| `humidity` | Numeric (%) | Relative humidity |
| `rainfall` | Numeric (mm) | Recent/seasonal precipitation |
| `soil_ph` | Numeric (pH) | Soil acidity/alkalinity |
| `crop_growth_stage` | Categorical | e.g., Seedling, Vegetative, Flowering, Fruiting |

### 2.2 Target Output
- Multi-class classification: `Low`, `Medium`, `High` disease risk.
- Return predicted class label, class probabilities (`P(Low)`, `P(Medium)`, `P(High)`), and top feature-contribution insights for farmer interpretability.

### 2.3 Dataset Integrity Rule
- Target labels must come from a defensible, documented source (observed agricultural records or validated agronomic risk criteria grounded in published pathology thresholds) — never arbitrary random labels.

---

## 3. Detailed Tasks
1. **EDA Script (`ai_models/risk_model/eda.py`):**
   - Inspect class distribution, missing values, feature ranges, outliers, and correlation heatmaps.
   - Save EDA summary plots and statistics to `ai_models/saved_models/risk_eda/`.
2. **Preprocessing & Split (`ai_models/risk_model/preprocessing.py`):**
   - Stratified train/validation/test split (e.g., 70/15/15) prior to fitting any scalers or encoders.
   - Build a unified `sklearn.pipeline.Pipeline` with `ColumnTransformer` (imputation + `StandardScaler` for numeric, `OneHotEncoder(handle_unknown="ignore")` for categorical).
   - Evaluate class weighting (`class_weight="balanced"` or sample weights) if risk classes are imbalanced.
3. **Training & Benchmarking (`ai_models/risk_model/train_risk_model.py`):**
   - Train and tune:
     - `LogisticRegression` (interpretable linear baseline)
     - `RandomForestClassifier` (bagging ensemble)
     - `XGBClassifier` (gradient boosted trees)
   - Evaluate every model on the held-out test set using:
     - **Accuracy**
     - **Macro & Weighted Precision, Recall, F1-score**
     - **Confusion Matrix** (saved as PNG + JSON)
4. **Backend Inference Module (`backend/ai/risk/`):**
   - Replace heuristic logic in `backend/ai/intelligence/risk_engine.py` with a clean `RiskPredictor` & `RiskModelManager` loading the saved `.pkl` pipeline.
   - Provide human-readable risk factor explanations alongside predicted probabilities.

---

## 4. Deliverable & Exit Criteria
- Saved best risk pipeline artifact (`ai_models/saved_models/risk_model.pkl`) and comparison report (`ai_models/saved_models/risk_benchmark.json`).
- Confusion matrix and feature importance plots saved for documentation.
- Unit tests verifying schema validation, inference determinism, and probability bounds.
