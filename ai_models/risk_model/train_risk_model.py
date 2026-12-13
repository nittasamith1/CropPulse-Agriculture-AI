"""
CropPulse – ML Disease Risk Training & Benchmarking Pipeline
Benchmarks Logistic Regression, Random Forest, and XGBoost on AgriDataValue original IoT records
using a chronological split (2020-2022 Train with 5-fold CV, 2023-2024 Temporal Test).
"""

import json
import os
import sys
from typing import Dict, Any, Tuple

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.pipeline import Pipeline
import xgboost as xgb

from ai_models.risk_model.preprocessing import (
    build_preprocessor,
    probability_to_risk_tier,
)

DATASET_PATH = "datasets/risk/agridatavalue_vine_disease_risk.csv"
OUTPUT_DIR = "ai_models/saved_models"
MODEL_SAVE_PATH = os.path.join(OUTPUT_DIR, "risk_model.pkl")
BENCHMARK_SAVE_PATH = os.path.join(OUTPUT_DIR, "risk_benchmark.json")
RANDOM_SEED = 42


def load_temporal_split(csv_path: str) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Split strictly by calendar year to prevent daily weather autocorrelation leakage."""
    df = pd.read_csv(csv_path)
    df["year"] = pd.to_datetime(df["date"]).dt.year
    train_df = df[df["year"] <= 2022].copy().reset_index(drop=True)
    test_df = df[df["year"] >= 2023].copy().reset_index(drop=True)
    return train_df, test_df


def evaluate_classifier(
    name: str,
    model: Pipeline,
    X_test: pd.DataFrame,
    y_test: pd.Series,
) -> Dict[str, Any]:
    """Compute comprehensive binary classification & probability calibration metrics."""
    y_prob = model.predict_proba(X_test)[:, 1]
    y_pred = (y_prob >= 0.5).astype(int)

    cm = confusion_matrix(y_test, y_pred, labels=[0, 1])
    report = classification_report(y_test, y_pred, output_dict=True, zero_division=0)
    tiers = [probability_to_risk_tier(float(p)) for p in y_prob]
    tier_counts = {t: tiers.count(t) for t in ("Low", "Medium", "High")}

    return {
        "model_name": name,
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision_pos": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall_pos": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1_pos": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "precision_macro": round(float(precision_score(y_test, y_pred, average="macro", zero_division=0)), 4),
        "recall_macro": round(float(recall_score(y_test, y_pred, average="macro", zero_division=0)), 4),
        "f1_macro": round(float(f1_score(y_test, y_pred, average="macro", zero_division=0)), 4),
        "f1_weighted": round(float(f1_score(y_test, y_pred, average="weighted", zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_test, y_prob)), 4),
        "brier_score": round(float(brier_score_loss(y_test, y_prob)), 4),
        "confusion_matrix": cm.tolist(),
        "classification_report": report,
        "test_risk_tier_distribution": tier_counts,
    }


def save_plots(results: list, best_name: str, best_pipeline: Pipeline, X_test: pd.DataFrame, y_test: pd.Series):
    """Save confusion matrices and model comparison chart."""
    fig, axes = plt.subplots(1, len(results), figsize=(14, 4))
    for ax, res in zip(axes, results):
        cm = np.array(res["confusion_matrix"])
        sns.heatmap(
            cm,
            annot=True,
            fmt="d",
            cmap="Greens",
            xticklabels=["No Disease (0)", "Disease (1)"],
            yticklabels=["No Disease (0)", "Disease (1)"],
            ax=ax,
        )
        ax.set_title(f"{res['model_name']}\nAUC={res['roc_auc']:.3f} | F1={res['f1_pos']:.3f}")
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "risk_confusion_matrices.png"), dpi=150)
    plt.close()

    # Comparison bar chart
    names = [r["model_name"] for r in results]
    metrics_to_plot = ["roc_auc", "f1_macro", "f1_pos", "accuracy"]
    x = np.arange(len(names))
    width = 0.2
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for i, m in enumerate(metrics_to_plot):
        vals = [r[m] for r in results]
        ax.bar(x + (i - 1.5) * width, vals, width, label=m)
    ax.set_xticks(x)
    ax.set_xticklabels(names)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("Crop Disease Risk ML Benchmark (2023-2024 Temporal Test Set)")
    ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(OUTPUT_DIR, "risk_model_comparison.png"), dpi=150)
    plt.close()


def train_and_benchmark(include_minmax: bool = False):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    train_df, test_df = load_temporal_split(DATASET_PATH)

    feature_cols = ["temperature", "humidity", "rainfall", "month"]
    if include_minmax:
        feature_cols += ["temp_min", "temp_max", "hum_min", "hum_max"]

    X_train = train_df[feature_cols]
    y_train = train_df["disease_present"]
    X_test = test_df[feature_cols]
    y_test = test_df["disease_present"]

    neg_count = int((y_train == 0).sum())
    pos_count = int((y_train == 1).sum())
    scale_pos_weight = neg_count / max(1, pos_count)

    print(
        f"[Split] Train (2020-2022): {len(X_train)} rows (pos={pos_count}, {pos_count/len(X_train):.1%}) | "
        f"Test (2023-2024): {len(X_test)} rows (pos={int(y_test.sum())}, {y_test.mean():.1%})"
    )

    candidates = {
        "Logistic Regression": Pipeline(
            [
                ("prep", build_preprocessor(include_minmax=include_minmax)),
                (
                    "clf",
                    LogisticRegression(
                        C=1.0,
                        class_weight="balanced",
                        max_iter=1000,
                        random_state=RANDOM_SEED,
                    ),
                ),
            ]
        ),
        "Random Forest": Pipeline(
            [
                ("prep", build_preprocessor(include_minmax=include_minmax)),
                (
                    "clf",
                    RandomForestClassifier(
                        n_estimators=250,
                        max_depth=6,
                        min_samples_leaf=5,
                        class_weight="balanced",
                        n_jobs=1,
                        random_state=RANDOM_SEED,
                    ),
                ),
            ]
        ),
        "XGBoost": Pipeline(
            [
                ("prep", build_preprocessor(include_minmax=include_minmax)),
                (
                    "clf",
                    xgb.XGBClassifier(
                        n_estimators=180,
                        max_depth=4,
                        learning_rate=0.05,
                        subsample=0.85,
                        colsample_bytree=0.85,
                        scale_pos_weight=scale_pos_weight,
                        tree_method="hist",
                        n_jobs=1,
                        random_state=RANDOM_SEED,
                        eval_metric="logloss",
                    ),
                ),
            ]
        ),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_SEED)
    results = []
    trained_models = {}

    for name, pipe in candidates.items():
        cv_scores = cross_validate(
            pipe,
            X_train,
            y_train,
            cv=cv,
            scoring=["roc_auc", "f1", "f1_macro"],
            n_jobs=1,
        )
        pipe.fit(X_train, y_train)
        test_res = evaluate_classifier(name, pipe, X_test, y_test)
        test_res["cv_roc_auc_mean"] = round(float(np.mean(cv_scores["test_roc_auc"])), 4)
        test_res["cv_roc_auc_std"] = round(float(np.std(cv_scores["test_roc_auc"])), 4)
        test_res["cv_f1_pos_mean"] = round(float(np.mean(cv_scores["test_f1"])), 4)
        results.append(test_res)
        trained_models[name] = pipe

        print(
            f"  {name:20s} | CV AUC={test_res['cv_roc_auc_mean']:.4f} | "
            f"Test AUC={test_res['roc_auc']:.4f} | Test Acc={test_res['accuracy']:.4f} | "
            f"Pos F1={test_res['f1_pos']:.4f} | Macro F1={test_res['f1_macro']:.4f} | "
            f"Brier={test_res['brier_score']:.4f}"
        )

    # Select best model strictly by Cross-Validation score (no test-set peeking)
    best_res = max(results, key=lambda r: (r["cv_roc_auc_mean"], r["cv_f1_pos_mean"]))
    best_name = best_res["model_name"]
    final_pipeline = trained_models[best_name]
    final_eval = best_res

    save_plots(results, best_name, final_pipeline, X_test, y_test)

    # Extract feature importances from selected model for interpretability
    feature_names = ["temperature", "humidity", "rainfall", "month_sin", "month_cos"]
    if include_minmax:
        feature_names += ["temp_min", "temp_max", "hum_min", "hum_max", "temp_range", "hum_range"]

    importances = {}
    clf_step = final_pipeline.named_steps["clf"]
    if hasattr(clf_step, "feature_importances_"):
        importances = {
            f: round(float(v), 4) for f, v in zip(feature_names, clf_step.feature_importances_)
        }
    elif hasattr(clf_step, "coef_"):
        importances = {
            f: round(float(abs(v)), 4) for f, v in zip(feature_names, clf_step.coef_[0])
        }

    artifact = {
        "pipeline": final_pipeline,
        "best_model_name": best_name,
        "calibrated": False,
        "include_minmax": include_minmax,
        "feature_columns": feature_cols,
        "feature_importances": importances,
        "dataset": DATASET_PATH,
        "supported_crops": ["Grapevine", "Grape"],
        "risk_thresholds": {"low_max": 0.30, "medium_max": 0.65},
        "version": "1.0.0",
    }
    joblib.dump(artifact, MODEL_SAVE_PATH)

    benchmark_report = {
        "dataset": DATASET_PATH,
        "split_strategy": "Temporal split: Train 2020-2022 (n=1032), Test 2023-2024 (n=479)",
        "include_minmax": include_minmax,
        "feature_columns": feature_cols,
        "candidates": results,
        "selected_model": final_eval,
        "feature_importances": importances,
        "limitations": (
            "Trained on observed AgriDataValue Grapevine IoT field data (2020-2024). "
            "Does not include soil_ph, crop_growth_stage, or non-grape crop labels."
        ),
    }
    with open(BENCHMARK_SAVE_PATH, "w", encoding="utf-8") as f:
        json.dump(benchmark_report, f, indent=2)

    print(f"\nSaved best risk pipeline ({best_name}) -> {MODEL_SAVE_PATH}")
    print(f"Saved benchmark report -> {BENCHMARK_SAVE_PATH}")


if __name__ == "__main__":
    train_and_benchmark(include_minmax=False)
