"""
CropPulse – Disease Model Evaluation
Evaluates a trained PyTorch model checkpoint on test or validation datasets,
including per-class metrics, confusion matrix, and inference latency (ms/image).
"""

import time
from typing import Dict, Any, List
import torch
import torch.nn as nn
from torch.utils.data import DataLoader

from ai_models.disease_model.utils import compute_metrics


def evaluate_model(
    model: nn.Module,
    data_loader: DataLoader,
    device: torch.device,
    classes: List[str],
) -> Dict[str, Any]:
    """Run evaluation loop across dataloader and report metrics + latency."""
    model.eval()
    criterion = nn.CrossEntropyLoss()
    total_loss = 0.0
    all_preds = []
    all_targets = []
    total_infer_sec = 0.0
    total_samples = 0

    with torch.inference_mode():
        for inputs, targets in data_loader:
            inputs, targets = inputs.to(device), targets.to(device)
            t0 = time.perf_counter()
            outputs = model(inputs)
            total_infer_sec += time.perf_counter() - t0

            loss = criterion(outputs, targets)
            total_loss += loss.item() * inputs.size(0)
            total_samples += inputs.size(0)

            preds = outputs.argmax(dim=-1)
            all_preds.extend(preds.cpu().tolist())
            all_targets.extend(targets.cpu().tolist())

    avg_loss = total_loss / max(1, total_samples)
    avg_ms = (total_infer_sec / max(1, total_samples)) * 1000.0
    metrics = compute_metrics(all_targets, all_preds, classes)
    metrics["eval_loss"] = round(avg_loss, 4)
    metrics["avg_inference_ms_per_image"] = round(avg_ms, 3)

    return metrics
