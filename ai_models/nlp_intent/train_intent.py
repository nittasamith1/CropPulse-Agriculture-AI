"""
CropPulse – NLP Farmer Query Intent Classifier Training Pipeline
Trains and cross-validates a lightweight TF-IDF (unigrams + bigrams) +
Logistic Regression pipeline on datasets/nlp/farmer_queries.csv.
Exports ai_models/saved_models/intent_classifier.pkl and intent_metrics.json.
"""

import argparse
import json
import os
import sys
import time
from typing import Dict, Any, List

import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from ai_models.nlp_intent.preprocess import (
    INTENT_LABELS,
    preprocess_farmer_query,
)


def extract_top_ngrams(pipeline: Pipeline, top_n: int = 8) -> Dict[str, List[Dict[str, Any]]]:
    """Inspect Logistic Regression coefficients to surface top predictive terms per intent."""
    vectorizer: TfidfVectorizer = pipeline.named_steps["tfidf"]
    clf: LogisticRegression = pipeline.named_steps["clf"]
    feature_names = np.array(vectorizer.get_feature_names_out())

    top_terms: Dict[str, List[Dict[str, Any]]] = {}
    for idx, class_name in enumerate(clf.classes_):
        coefs = clf.coef_[idx]
        top_indices = np.argsort(coefs)[::-1][:top_n]
        top_terms[str(class_name)] = [
            {"term": str(feature_names[i]), "weight": round(float(coefs[i]), 4)}
            for i in top_indices
        ]
    return top_terms


def plot_confusion_matrix(cm: np.ndarray, classes: List[str], out_path: str) -> None:
    """Save clean heatmap visualization of intent confusion matrix."""
    short_labels = [c.replace("_information", "").replace("_", "\n") for c in classes]
    fig, ax = plt.subplots(figsize=(7.5, 6))
    im = ax.imshow(cm, interpolation="nearest", cmap=plt.cm.Greens)
    ax.figure.colorbar(im, ax=ax)

    ax.set(
        xticks=np.arange(len(classes)),
        yticks=np.arange(len(classes)),
        xticklabels=short_labels,
        yticklabels=short_labels,
        ylabel="True Intent",
        xlabel="Predicted Intent",
        title="CropPulse NLP Intent Confusion Matrix (Held-Out Test)",
    )
    plt.setp(ax.get_xticklabels(), rotation=20, ha="right", rotation_mode="anchor")

    thresh = cm.max() / 2.0 if cm.max() > 0 else 0.5
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j,
                i,
                format(cm[i, j], "d"),
                ha="center",
                va="center",
                color="white" if cm[i, j] > thresh else "black",
                fontweight="bold",
            )

    fig.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close(fig)


def train_intent_classifier(
    data_path: str = "datasets/nlp/farmer_queries.csv",
    model_out: str = "ai_models/saved_models/intent_classifier.pkl",
    metrics_out: str = "ai_models/saved_models/intent_metrics.json",
    cm_out: str = "ai_models/saved_models/intent_confusion_matrix.png",
    confidence_threshold: float = 0.38,
    random_state: int = 42,
) -> Dict[str, Any]:
    """Load dataset, run CV tuning, evaluate on stratified 20% test split, and save artifacts."""
    df = pd.read_csv(data_path)
    if not {"query", "intent"}.issubset(df.columns):
        raise ValueError(f"Expected columns ['query', 'intent'] in {data_path}")

    df = df.dropna(subset=["query", "intent"]).copy()
    df["query_clean_key"] = df["query"].astype(str).str.lower().str.strip()
    df = df.drop_duplicates(subset=["query_clean_key"]).reset_index(drop=True)

    unknown_intents = set(df["intent"].unique()) - set(INTENT_LABELS)
    if unknown_intents:
        raise ValueError(f"Unexpected intent labels in dataset: {unknown_intents}")

    X = df["query"].astype(str).tolist()
    y = df["intent"].astype(str).tolist()

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        stratify=y,
        random_state=random_state,
    )

    # Confirm zero query leakage across train and test
    train_set = {q.lower().strip() for q in X_train}
    test_set = {q.lower().strip() for q in X_test}
    assert len(train_set & test_set) == 0, "Duplicate queries leaked across split!"

    base_pipeline = Pipeline(
        steps=[
            (
                "tfidf",
                TfidfVectorizer(
                    preprocessor=preprocess_farmer_query,
                    lowercase=False,  # preprocessor handles lowercasing
                    token_pattern=r"(?u)\b[a-z]{2,}\b",
                    sublinear_tf=True,
                ),
            ),
            (
                "clf",
                LogisticRegression(
                    max_iter=1500,
                    class_weight="balanced",
                    random_state=random_state,
                ),
            ),
        ]
    )

    param_grid = {
        "tfidf__ngram_range": [(1, 1), (1, 2)],
        "tfidf__min_df": [1, 2],
        "clf__C": [0.5, 1.0, 2.0, 5.0, 10.0],
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=random_state)
    grid = GridSearchCV(
        estimator=base_pipeline,
        param_grid=param_grid,
        scoring="f1_macro",
        cv=cv,
        n_jobs=1,
        refit=True,
    )
    grid.fit(X_train, y_train)
    best_pipeline: Pipeline = grid.best_estimator_

    # Measure held-out test metrics and per-query latency
    y_pred = best_pipeline.predict(X_test)
    y_proba = best_pipeline.predict_proba(X_test)

    latencies_ms: List[float] = []
    for q in X_test:
        t0 = time.perf_counter()
        best_pipeline.predict_proba([q])
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

    accuracy = float(accuracy_score(y_test, y_pred))
    macro_p, macro_r, macro_f1, _ = precision_recall_fscore_support(
        y_test, y_pred, average="macro", zero_division=0
    )
    cls_report = classification_report(
        y_test, y_pred, labels=INTENT_LABELS, output_dict=True, zero_division=0
    )
    cm = confusion_matrix(y_test, y_pred, labels=INTENT_LABELS)

    misclassified: List[Dict[str, Any]] = []
    max_probs = y_proba.max(axis=1)
    for text, true_lbl, pred_lbl, conf in zip(X_test, y_test, y_pred, max_probs):
        if true_lbl != pred_lbl:
            misclassified.append(
                {
                    "query": text,
                    "true_intent": true_lbl,
                    "predicted_intent": pred_lbl,
                    "confidence": round(float(conf), 4),
                }
            )

    top_ngrams = extract_top_ngrams(best_pipeline, top_n=8)

    os.makedirs(os.path.dirname(model_out), exist_ok=True)
    artifact = {
        "pipeline": best_pipeline,
        "classes": list(best_pipeline.named_steps["clf"].classes_),
        "intent_order": INTENT_LABELS,
        "version": "1.0.0",
        "algorithm": "TF-IDF + LogisticRegression",
        "confidence_threshold": confidence_threshold,
        "best_params": grid.best_params_,
        "cv_macro_f1": round(float(grid.best_score_), 4),
        "test_accuracy": round(accuracy, 4),
        "test_macro_f1": round(float(macro_f1), 4),
        "top_ngrams": top_ngrams,
    }
    joblib.dump(artifact, model_out)

    plot_confusion_matrix(cm, INTENT_LABELS, cm_out)

    metrics_payload = {
        "dataset_path": data_path,
        "total_records": len(df),
        "train_records": len(X_train),
        "test_records": len(X_test),
        "algorithm": "TF-IDF + LogisticRegression",
        "best_params": grid.best_params_,
        "cv_5fold_macro_f1": round(float(grid.best_score_), 4),
        "test_accuracy": round(accuracy, 4),
        "test_macro_precision": round(float(macro_p), 4),
        "test_macro_recall": round(float(macro_r), 4),
        "test_macro_f1": round(float(macro_f1), 4),
        "mean_inference_latency_ms": round(float(np.mean(latencies_ms)), 4),
        "p95_inference_latency_ms": round(float(np.percentile(latencies_ms, 95)), 4),
        "confidence_threshold": confidence_threshold,
        "labels": INTENT_LABELS,
        "confusion_matrix": cm.tolist(),
        "per_class_metrics": {
            lbl: {
                "precision": round(float(cls_report[lbl]["precision"]), 4),
                "recall": round(float(cls_report[lbl]["recall"]), 4),
                "f1_score": round(float(cls_report[lbl]["f1-score"]), 4),
                "support": int(cls_report[lbl]["support"]),
            }
            for lbl in INTENT_LABELS
        },
        "top_indicative_ngrams": top_ngrams,
        "misclassified_test_samples": misclassified,
    }

    with open(metrics_out, "w", encoding="utf-8") as f:
        json.dump(metrics_payload, f, indent=2)

    return metrics_payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train CropPulse NLP Intent Classifier")
    parser.add_argument("--data", default="datasets/nlp/farmer_queries.csv")
    parser.add_argument("--model-out", default="ai_models/saved_models/intent_classifier.pkl")
    parser.add_argument("--metrics-out", default="ai_models/saved_models/intent_metrics.json")
    parser.add_argument("--cm-out", default="ai_models/saved_models/intent_confusion_matrix.png")
    args = parser.parse_args()

    result = train_intent_classifier(
        data_path=args.data,
        model_out=args.model_out,
        metrics_out=args.metrics_out,
        cm_out=args.cm_out,
    )
    print(f"5-fold CV Macro F1: {result['cv_5fold_macro_f1']:.4f}")
    print(f"Test Accuracy:      {result['test_accuracy']:.4f}")
    print(f"Test Macro F1:      {result['test_macro_f1']:.4f}")
    print(f"Mean Latency (ms):  {result['mean_inference_latency_ms']:.4f}")
    print(f"Misclassified:      {len(result['misclassified_test_samples'])}/{result['test_records']}")
