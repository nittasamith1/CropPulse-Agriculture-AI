"""
tests/test_disease_architectures.py – Phase 3 Deep Learning Architecture & Dataset Tests
Verifies EfficientNet-B0, MobileNetV3-Large, ResNet50, MobileNetV2 instantiation,
state_dict architecture inference, stratified dataset splitting with clean val transforms,
and evaluation metrics computation.
"""

import os
import tempfile
import pytest
import torch
from PIL import Image
from torch.utils.data import DataLoader, TensorDataset

from backend.ai.disease.model import build_disease_model, infer_architecture_from_state_dict
from backend.ai.disease.explainability import GradCAM
from ai_models.disease_model.config import TrainingConfig
from ai_models.disease_model.dataset import create_dataloaders
from ai_models.disease_model.evaluate import evaluate_model


@pytest.mark.parametrize(
    "arch_key,expected_name",
    [
        ("efficientnet_b0", "EfficientNet-B0"),
        ("mobilenet_v3_large", "MobileNetV3-Large"),
        ("resnet50", "ResNet50"),
        ("mobilenet_v2", "MobileNetV2"),
    ],
)
def test_supported_architectures_forward_and_gradcam(arch_key, expected_name):
    model = build_disease_model(num_classes=38, pretrained=False, architecture=arch_key)
    model.eval()
    assert model.architecture_name == expected_name
    assert infer_architecture_from_state_dict(model.state_dict()) == arch_key

    x = torch.randn(1, 3, 224, 224)
    with torch.inference_mode():
        out = model(x)
    assert out.shape == (1, 38)

    # Verify Grad-CAM hook compatibility on target convolutional layer
    cam = GradCAM(model=model, target_layer=model.get_features_layer())
    try:
        heatmap = cam.generate_heatmap(x.clone(), class_idx=0)
        assert heatmap.ndim == 2
        assert 0.0 <= float(heatmap.min()) <= float(heatmap.max()) <= 1.0
    finally:
        cam.close()


def test_stratified_dataloaders_clean_val_transforms():
    """Verify val/test subsets use deterministic val_tf rather than random train augmentations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        classes = ["ClassA", "ClassB"]
        for c_idx, cls_name in enumerate(classes):
            cdir = os.path.join(tmpdir, cls_name)
            os.makedirs(cdir, exist_ok=True)
            for i in range(10):
                img = Image.new("RGB", (240, 240), color=(40 * (c_idx + 1), 120, 40 + i * 5))
                img.save(os.path.join(cdir, f"img_{i}.jpg"))

        cfg = TrainingConfig(data_dir=tmpdir, num_classes=2, batch_size=4, num_workers=0)
        train_loader, val_loader, test_loader, found_classes = create_dataloaders(cfg)
        assert found_classes == classes
        assert len(train_loader.dataset) == 14
        assert len(val_loader.dataset) == 3
        assert len(test_loader.dataset) == 3

        # Val dataset tensor must be deterministic across two accesses
        x1, y1 = val_loader.dataset[0]
        x2, y2 = val_loader.dataset[0]
        assert y1 == y2
        assert torch.allclose(x1, x2)


def test_evaluate_model_metrics_and_latency():
    model = build_disease_model(num_classes=3, pretrained=False, architecture="efficientnet_b0")
    x = torch.randn(6, 3, 224, 224)
    y = torch.tensor([0, 1, 2, 0, 1, 2])
    loader = DataLoader(TensorDataset(x, y), batch_size=3)

    metrics = evaluate_model(model, loader, torch.device("cpu"), ["A", "B", "C"])
    assert "accuracy" in metrics
    assert "macro_f1" in metrics
    assert "per_class" in metrics
    assert len(metrics["per_class"]) == 3
    assert len(metrics["confusion_matrix"]) == 3
    assert metrics["avg_inference_ms_per_image"] > 0.0
