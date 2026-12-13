"""
CropPulse – Disease Training Utilities & Metrics
Calculates Accuracy, Macro/Weighted Precision, Recall, F1-Score, Per-Class Report, and Confusion Matrix.
"""

from typing import Dict, Any, List
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix


def compute_metrics(y_true: list, y_pred: list, classes: List[str]) -> Dict[str, Any]:
    """Compute comprehensive overall and per-class classification metrics."""
    acc = accuracy_score(y_true, y_pred)
    w_prec, w_rec, w_f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="weighted", zero_division=0
    )
    m_prec, m_rec, m_f1, _ = precision_recall_fscore_support(
        y_true, y_pred, average="macro", zero_division=0
    )
    labels = list(range(len(classes)))
    cm = confusion_matrix(y_true, y_pred, labels=labels)

    class_prec, class_rec, class_f1, class_sup = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, average=None, zero_division=0
    )

    per_class = {}
    for i, cls_name in enumerate(classes):
        per_class[cls_name] = {
            "precision": round(float(class_prec[i]), 4),
            "recall": round(float(class_rec[i]), 4),
            "f1": round(float(class_f1[i]), 4),
            "support": int(class_sup[i]),
        }

    return {
        "accuracy": round(float(acc), 4),
        "precision": round(float(w_prec), 4),
        "recall": round(float(w_rec), 4),
        "f1_score": round(float(w_f1), 4),
        "macro_precision": round(float(m_prec), 4),
        "macro_recall": round(float(m_rec), 4),
        "macro_f1": round(float(m_f1), 4),
        "per_class": per_class,
        "confusion_matrix": cm.tolist(),
    }


def save_confusion_matrix_plot(
    cm: list,
    classes: List[str],
    output_path: str,
    title: str = "Crop Disease Confusion Matrix",
) -> None:
    """Save confusion matrix heatmap image."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    arr = np.array(cm)
    fig, ax = plt.subplots(figsize=(12, 10))
    im = ax.imshow(arr, interpolation="nearest", cmap="Greens")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    ax.set_title(title)
    ax.set_xlabel("Predicted Class Index")
    ax.set_ylabel("True Class Index")
    if len(classes) <= 15:
        ticks = np.arange(len(classes))
        ax.set_xticks(ticks)
        ax.set_yticks(ticks)
        ax.set_xticklabels(classes, rotation=45, ha="right", fontsize=8)
        ax.set_yticklabels(classes, fontsize=8)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
