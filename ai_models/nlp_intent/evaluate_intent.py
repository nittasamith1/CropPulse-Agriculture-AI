"""
CropPulse – Standalone Evaluation Script for the Trained NLP Intent Classifier
Evaluates saved intent_classifier.pkl against held-out or external CSV queries.
"""

import argparse
import json
import os
import sys
from typing import Dict, Any

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from ai_models.nlp_intent.preprocess import INTENT_LABELS


def evaluate_intent_model(
    model_path: str = "ai_models/saved_models/intent_classifier.pkl",
    data_path: str = "datasets/nlp/farmer_queries.csv",
    held_out_only: bool = True,
    random_state: int = 42,
) -> Dict[str, Any]:
    """Load saved intent classifier artifact and compute evaluation report."""
    artifact = joblib.load(model_path)
    pipeline = artifact["pipeline"]

    df = pd.read_csv(data_path).dropna(subset=["query", "intent"]).copy()
    df["query_clean_key"] = df["query"].astype(str).str.lower().str.strip()
    df = df.drop_duplicates(subset=["query_clean_key"]).reset_index(drop=True)

    X = df["query"].astype(str).tolist()
    y = df["intent"].astype(str).tolist()

    if held_out_only:
        _, X_eval, _, y_eval = train_test_split(
            X, y, test_size=0.20, stratify=y, random_state=random_state
        )
    else:
        X_eval, y_eval = X, y

    y_pred = pipeline.predict(X_eval)
    report = classification_report(y_eval, y_pred, labels=INTENT_LABELS, output_dict=True, zero_division=0)
    cm = confusion_matrix(y_eval, y_pred, labels=INTENT_LABELS)

    return {
        "model_path": model_path,
        "evaluated_samples": len(X_eval),
        "held_out_split": held_out_only,
        "accuracy": round(float(accuracy_score(y_eval, y_pred)), 4),
        "macro_f1": round(float(report["macro avg"]["f1-score"]), 4),
        "confusion_matrix": cm.tolist(),
        "classification_report": report,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate CropPulse NLP Intent Classifier")
    parser.add_argument("--model", default="ai_models/saved_models/intent_classifier.pkl")
    parser.add_argument("--data", default="datasets/nlp/farmer_queries.csv")
    parser.add_argument("--full-dataset", action="store_true")
    args = parser.parse_args()

    res = evaluate_intent_model(
        model_path=args.model,
        data_path=args.data,
        held_out_only=not args.full_dataset,
    )
    print(json.dumps(res, indent=2))
