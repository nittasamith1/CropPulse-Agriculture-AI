"""
CropPulse – PyTorch Disease Model Training & Multi-Architecture Benchmarking Pipeline
Supports EfficientNet-B0 (baseline), MobileNetV3-Large, and ResNet50.
Saves checkpoints with explicit architecture & class metadata for reliable serving.
"""

import argparse
import csv
import json
import os
import shutil
import sys
from typing import Dict, Any, List, Optional

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import torch
import torch.nn as nn
from torch.optim import AdamW
from torch.optim.lr_scheduler import CosineAnnealingLR
from loguru import logger

from ai_models.disease_model.config import TrainingConfig
from ai_models.disease_model.dataset import create_dataloaders
from ai_models.disease_model.model import build_disease_model
from ai_models.disease_model.evaluate import evaluate_model
from ai_models.disease_model.calibration import (
    collect_logits_and_targets,
    compute_calibration_metrics,
    compute_selective_risk_coverage,
    fit_temperature_scaling,
)
from ai_models.disease_model.utils import save_confusion_matrix_plot
from backend.ai.crop_catalog import extract_raw_crop_name, normalize_target_crop


def train_disease_pipeline(config: Optional[TrainingConfig] = None) -> Optional[Dict[str, Any]]:
    """Execute PyTorch transfer-learning training and evaluation for a single architecture."""
    if config is None:
        config = TrainingConfig()

    torch.manual_seed(config.seed)
    os.makedirs(config.output_dir, exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Starting Disease Model Training [{config.architecture}] on {device}...")

    try:
        train_loader, val_loader, test_loader, classes = create_dataloaders(config)
    except FileNotFoundError as e:
        logger.error(f"Cannot start training: {e}")
        return None

    logger.info(
        f"Architecture: {config.architecture} | Classes: {len(classes)} | "
        f"Train batches: {len(train_loader)} | Val batches: {len(val_loader)}"
    )

    model = build_disease_model(
        num_classes=len(classes),
        pretrained=True,
        dropout_rate=config.dropout_rate,
        freeze_base=True,
        architecture=config.architecture,
    ).to(device)

    criterion = nn.CrossEntropyLoss(label_smoothing=config.label_smoothing)
    optimizer = AdamW(model.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay)
    scheduler = CosineAnnealingLR(optimizer, T_max=config.epochs, eta_min=config.lr_min)

    best_val_f1 = 0.0
    patience_counter = 0
    history = []

    arch_model_path = os.path.join(config.output_dir, f"disease_{config.architecture}.pth")

    for epoch in range(1, config.epochs + 1):
        if epoch == config.freeze_epochs + 1:
            logger.info(f"Unfreezing {config.architecture} backbone for fine-tuning...")
            model.set_backbone_trainable(True)
            for param_group in optimizer.param_groups:
                param_group["lr"] = config.learning_rate * 0.2

        model.train()
        running_loss = 0.0
        correct = 0
        total = 0

        for inputs, targets in train_loader:
            inputs, targets = inputs.to(device), targets.to(device)
            optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, targets)
            loss.backward()
            optimizer.step()

            running_loss += loss.item() * inputs.size(0)
            preds = outputs.argmax(dim=-1)
            correct += (preds == targets).sum().item()
            total += targets.size(0)

        scheduler.step()
        train_loss = running_loss / max(1, total)
        train_acc = correct / max(1, total)

        val_metrics = evaluate_model(model, val_loader, device, classes)
        val_f1 = val_metrics["macro_f1"]
        val_acc = val_metrics["accuracy"]

        logger.info(
            f"[{config.architecture}] Epoch [{epoch}/{config.epochs}] | "
            f"Train Loss: {train_loss:.4f} Acc: {train_acc:.4f} | "
            f"Val Loss: {val_metrics['eval_loss']:.4f} Acc: {val_acc:.4f} Macro-F1: {val_f1:.4f}"
        )

        history.append({
            "epoch": epoch,
            "train_loss": round(train_loss, 4),
            "train_acc": round(train_acc, 4),
            "val_loss": val_metrics["eval_loss"],
            "val_acc": val_acc,
            "val_f1": val_metrics["f1_score"],
            "val_macro_f1": val_f1,
        })

        if val_f1 >= best_val_f1:
            best_val_f1 = val_f1
            patience_counter = 0
            checkpoint = {
                "architecture": config.architecture,
                "architecture_display": getattr(model, "architecture_name", config.architecture),
                "classes": classes,
                "version": "2.0.0",
                "state_dict": model.state_dict(),
            }
            torch.save(checkpoint, arch_model_path)
            logger.success(f"Checkpoint saved to {arch_model_path} (Val Macro-F1: {val_f1:.4f})")
        else:
            patience_counter += 1
            if patience_counter >= config.patience_early_stopping:
                logger.warning(f"Early stopping triggered at epoch {epoch}")
                break

    hist_path = os.path.join(config.output_dir, f"disease_{config.architecture}_history.json")
    with open(hist_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)

    calibration_report = None
    calibrated_temperature = 1.0
    if os.path.exists(arch_model_path):
        ckpt = torch.load(arch_model_path, map_location=device, weights_only=False)
        model.load_state_dict(ckpt["state_dict"])
        val_logits, val_targets = collect_logits_and_targets(model, val_loader, device)
        calibration_report = fit_temperature_scaling(val_logits, val_targets)
        calibrated_temperature = calibration_report["temperature"]
        ckpt["temperature"] = calibrated_temperature
        ckpt["calibration_metrics"] = calibration_report
        torch.save(ckpt, arch_model_path)
        logger.info(
            f"[{config.architecture}] Temperature scaling fitted: T={calibrated_temperature} | "
            f"ECE {calibration_report['before_scaling']['ece']:.4f} -> {calibration_report['after_scaling']['ece']:.4f}"
        )

    test_metrics = None
    if test_loader is not None and os.path.exists(arch_model_path):
        ckpt = torch.load(arch_model_path, map_location=device, weights_only=False)
        model.load_state_dict(ckpt["state_dict"])
        test_metrics = evaluate_model(model, test_loader, device, classes)
        test_logits, test_targets = collect_logits_and_targets(model, test_loader, device)
        test_metrics["calibration"] = compute_calibration_metrics(
            test_logits, test_targets, temperature=calibrated_temperature
        )
        test_metrics["selective_risk_coverage"] = compute_selective_risk_coverage(
            test_logits, test_targets, temperature=calibrated_temperature
        )
        cm_path = os.path.join(config.output_dir, f"disease_{config.architecture}_cm.png")
        save_confusion_matrix_plot(
            test_metrics["confusion_matrix"],
            classes,
            cm_path,
            title=f"{config.architecture} Test Confusion Matrix (Acc={test_metrics['accuracy']:.3f})",
        )
        logger.success(
            f"[{config.architecture}] Final Test Acc: {test_metrics['accuracy']:.4f} | "
            f"Macro-F1: {test_metrics['macro_f1']:.4f} | ECE(cal): {test_metrics['calibration']['ece']:.4f} | "
            f"Latency: {test_metrics['avg_inference_ms_per_image']} ms/img"
        )

    return {
        "architecture": config.architecture,
        "checkpoint_path": arch_model_path,
        "size_mb": round(os.path.getsize(arch_model_path) / (1024 * 1024), 2) if os.path.exists(arch_model_path) else None,
        "temperature": calibrated_temperature,
        "calibration_report": calibration_report,
        "history": history,
        "test_metrics": test_metrics,
    }


def compare_architectures(
    architectures: List[str],
    data_dir: str,
    epochs: int,
    output_dir: str = "./ai_models/saved_models",
) -> Dict[str, Any]:
    """Train and benchmark multiple architectures on identical stratified splits."""
    results = []
    for arch in architectures:
        cfg = TrainingConfig(
            data_dir=data_dir,
            architecture=arch,
            epochs=epochs,
            output_dir=output_dir,
            use_grouped_quality_pipeline=True,
        )
        res = train_disease_pipeline(cfg)
        if res is not None:
            results.append(res)

    summary_path = os.path.join(output_dir, "disease_benchmark.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump({"architectures": results}, f, indent=2)
    logger.info(f"Saved multi-architecture benchmark to {summary_path}")
    return {"architectures": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CropPulse Disease Model Training & Comparison")
    parser.add_argument("--data-dir", default="./datasets/disease/dataset")
    parser.add_argument("--arch", default="efficientnet_b0", choices=["efficientnet_b0", "mobilenet_v3_large", "resnet50"])
    parser.add_argument("--epochs", type=int, default=15)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--compare-all", action="store_true", help="Benchmark EfficientNet-B0, MobileNetV3, and ResNet50")
    parser.add_argument("--strict-20-crops", action="store_true", help="Abort if dataset contains classes outside the 20 CropPulse crops")
    parser.add_argument("--deploy", action="store_true", help="Copy trained checkpoint to ai_models/disease_model/disease_model.pth and export disease_labels.csv")
    args = parser.parse_args()

    if args.strict_20_crops and os.path.isdir(args.data_dir):
        invalid = [
            d for d in sorted(os.listdir(args.data_dir))
            if os.path.isdir(os.path.join(args.data_dir, d))
            and d not in ("train", "val", "test")
            and normalize_target_crop(extract_raw_crop_name(d)) is None
        ]
        if invalid:
            raise SystemExit(
                f"Found classes outside the 20 CropPulse crops: {invalid}. "
                "Run 'python -m ai_models.disease_model.prepare_20_crops --prune-non-target' first."
            )

    if args.compare_all:
        compare_architectures(
            ["efficientnet_b0", "mobilenet_v3_large", "resnet50"],
            data_dir=args.data_dir,
            epochs=args.epochs,
        )
    else:
        cfg = TrainingConfig(
            data_dir=args.data_dir,
            architecture=args.arch,
            epochs=args.epochs,
            batch_size=args.batch_size,
            use_grouped_quality_pipeline=True,
        )
        res = train_disease_pipeline(cfg)
        if args.deploy and res and res.get("checkpoint_path") and os.path.exists(res["checkpoint_path"]):
            deploy_path = "./ai_models/disease_model/disease_model.pth"
            shutil.copy2(res["checkpoint_path"], deploy_path)
            ckpt = torch.load(deploy_path, map_location="cpu", weights_only=False)
            classes = ckpt.get("classes", [])
            if classes:
                os.makedirs("./datasets/disease", exist_ok=True)
                with open("./datasets/disease/disease_labels.csv", "w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(["index", "class_key", "display_name"])
                    for idx, cls_key in enumerate(classes):
                        writer.writerow([idx, cls_key, cls_key.replace("___", " - ").replace("_", " ")])
            logger.success(f"Deployed checkpoint ({len(classes)} classes) to {deploy_path}")
