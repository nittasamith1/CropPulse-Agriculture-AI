"""
CropPulse – Post-Hoc Probability Calibration & Selective Risk-Coverage Evaluation
Fits Temperature Scaling (T > 0) on held-out validation logits so confidence
scores align better with empirical correctness, and evaluates Expected Calibration
Error (ECE), Multiclass Brier Score, NLL, and Selective Accuracy vs. Coverage.
"""

from typing import Any, Dict, List, Tuple
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from scipy.optimize import minimize_scalar
from torch.utils.data import DataLoader


def collect_logits_and_targets(
    model: nn.Module,
    data_loader: DataLoader,
    device: torch.device,
) -> Tuple[torch.Tensor, torch.Tensor]:
    """Run inference over a loader and return raw logits and integer labels on CPU."""
    model.eval()
    logits_list: List[torch.Tensor] = []
    targets_list: List[torch.Tensor] = []
    with torch.inference_mode():
        for inputs, targets in data_loader:
            inputs = inputs.to(device)
            outputs = model(inputs)
            logits_list.append(outputs.detach().cpu())
            targets_list.append(targets.detach().cpu())
    return torch.cat(logits_list, dim=0), torch.cat(targets_list, dim=0)


def compute_calibration_metrics(
    logits: torch.Tensor,
    targets: torch.Tensor,
    temperature: float = 1.0,
    n_bins: int = 10,
) -> Dict[str, Any]:
    """Compute NLL, Multiclass Brier Score, ECE, and MCE for given logits & temperature."""
    t_clamped = max(0.05, float(temperature))
    scaled_logits = logits / t_clamped
    probs = F.softmax(scaled_logits, dim=-1).numpy()
    y_true = targets.numpy().astype(np.int64)

    nll = float(F.cross_entropy(scaled_logits, targets).item())
    num_classes = probs.shape[1]
    one_hot = np.eye(num_classes, dtype=np.float64)[y_true]
    brier = float(np.mean(np.sum((probs - one_hot) ** 2, axis=1)))

    confidences = np.max(probs, axis=1)
    preds = np.argmax(probs, axis=1)
    correctness = (preds == y_true).astype(np.float64)

    bin_edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    mce = 0.0
    bins_detail: List[Dict[str, float]] = []

    for b in range(n_bins):
        low, high = bin_edges[b], bin_edges[b + 1]
        if b == 0:
            mask = (confidences >= low) & (confidences <= high)
        else:
            mask = (confidences > low) & (confidences <= high)
        count = int(np.sum(mask))
        if count == 0:
            continue
        avg_conf = float(np.mean(confidences[mask]))
        avg_acc = float(np.mean(correctness[mask]))
        gap = abs(avg_acc - avg_conf)
        ece += (count / len(y_true)) * gap
        mce = max(mce, gap)
        bins_detail.append({
            "bin_low": round(float(low), 2),
            "bin_high": round(float(high), 2),
            "count": count,
            "avg_confidence": round(avg_conf, 4),
            "empirical_accuracy": round(avg_acc, 4),
            "calibration_gap": round(float(gap), 4),
        })

    return {
        "temperature": round(t_clamped, 4),
        "accuracy": round(float(np.mean(correctness)), 4),
        "nll": round(nll, 4),
        "brier_score": round(brier, 4),
        "ece": round(float(ece), 4),
        "mce": round(float(mce), 4),
        "bins": bins_detail,
    }


def fit_temperature_scaling(
    logits: torch.Tensor,
    targets: torch.Tensor,
    bounds: Tuple[float, float] = (0.25, 5.0),
) -> Dict[str, Any]:
    """
    Fit optimal scalar temperature T minimizing NLL on validation logits
    and return before/after calibration metrics.
    """
    before = compute_calibration_metrics(logits, targets, temperature=1.0)

    def _nll_objective(t_val: float) -> float:
        return float(F.cross_entropy(logits / float(t_val), targets).item())

    res = minimize_scalar(_nll_objective, bounds=bounds, method="bounded")
    opt_t = round(float(res.x), 4) if res.success else 1.0
    after = compute_calibration_metrics(logits, targets, temperature=opt_t)

    return {
        "temperature": opt_t,
        "before_scaling": before,
        "after_scaling": after,
    }


def compute_selective_risk_coverage(
    logits: torch.Tensor,
    targets: torch.Tensor,
    temperature: float = 1.0,
    thresholds: Tuple[float, ...] = (0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90),
) -> List[Dict[str, float]]:
    """Measure accuracy vs. coverage as low-confidence predictions are gated to UNCERTAIN."""
    probs = F.softmax(logits / max(0.05, float(temperature)), dim=-1).numpy()
    confidences = np.max(probs, axis=1)
    preds = np.argmax(probs, axis=1)
    y_true = targets.numpy().astype(np.int64)
    total = max(1, len(y_true))

    curve: List[Dict[str, float]] = []
    for thr in thresholds:
        accepted = confidences >= thr
        acc_count = int(np.sum(accepted))
        cov = acc_count / total
        sel_acc = float(np.mean(preds[accepted] == y_true[accepted])) if acc_count > 0 else 0.0
        curve.append({
            "threshold": round(float(thr), 2),
            "accepted_count": acc_count,
            "coverage": round(float(cov), 4),
            "selective_accuracy": round(float(sel_acc), 4),
        })
    return curve
