"""
CropPulse – PyTorch Disease Detection Model Architectures
Deep Learning Transfer Learning for Plant Disease Classification.
Supports EfficientNet-B0 (baseline), MobileNetV3-Large, ResNet50, and legacy MobileNetV2 checkpoints.
"""

from typing import Optional
import torch
import torch.nn as nn
from torchvision.models import (
    efficientnet_b0,
    EfficientNet_B0_Weights,
    mobilenet_v2,
    mobilenet_v3_large,
    MobileNet_V3_Large_Weights,
    resnet50,
    ResNet50_Weights,
)


class BaseDiseaseModel(nn.Module):
    """Common interface for all CropPulse leaf disease vision backbones."""

    architecture_name: str = "Unknown"

    def get_features_layer(self) -> nn.Module:
        raise NotImplementedError

    def set_backbone_trainable(self, trainable: bool) -> None:
        raise NotImplementedError


class CropDiseaseMobileNet(BaseDiseaseModel):
    """Legacy MobileNetV2 architecture (used by initial pre-trained checkpoint)."""

    architecture_name = "MobileNetV2"

    def __init__(self, num_classes: int = 38):
        super().__init__()
        self.num_classes = num_classes
        self.backbone = mobilenet_v2(num_classes=num_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.backbone(x)

    def get_features_layer(self) -> nn.Module:
        return self.backbone.features[-1]

    def set_backbone_trainable(self, trainable: bool) -> None:
        for param in self.backbone.features.parameters():
            param.requires_grad = trainable


class CropDiseaseEfficientNet(BaseDiseaseModel):
    """EfficientNet-B0 transfer learning baseline for crop leaf disease detection."""

    architecture_name = "EfficientNet-B0"

    def __init__(
        self,
        num_classes: int = 38,
        pretrained: bool = False,
        dropout_rate: float = 0.3,
        freeze_base: bool = False,
    ):
        super().__init__()
        self.num_classes = num_classes
        weights = EfficientNet_B0_Weights.DEFAULT if pretrained else None
        self.backbone = efficientnet_b0(weights=weights)

        if freeze_base:
            self.set_backbone_trainable(False)

        in_features = self.backbone.classifier[1].in_features
        self.backbone.classifier = nn.Sequential(
            nn.Dropout(p=dropout_rate),
            nn.Linear(in_features, 512),
            nn.BatchNorm1d(512),
            nn.SiLU(inplace=True),
            nn.Dropout(p=dropout_rate / 2.0),
            nn.Linear(512, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.backbone(x)

    def get_features_layer(self) -> nn.Module:
        return self.backbone.features[-1]

    def set_backbone_trainable(self, trainable: bool) -> None:
        for param in self.backbone.features.parameters():
            param.requires_grad = trainable


class CropDiseaseMobileNetV3(BaseDiseaseModel):
    """MobileNetV3-Large lightweight transfer learning candidate."""

    architecture_name = "MobileNetV3-Large"

    def __init__(
        self,
        num_classes: int = 38,
        pretrained: bool = False,
        dropout_rate: float = 0.25,
        freeze_base: bool = False,
    ):
        super().__init__()
        self.num_classes = num_classes
        weights = MobileNet_V3_Large_Weights.DEFAULT if pretrained else None
        self.backbone = mobilenet_v3_large(weights=weights)

        if freeze_base:
            self.set_backbone_trainable(False)

        in_features = self.backbone.classifier[0].in_features
        self.backbone.classifier = nn.Sequential(
            nn.Linear(in_features, 512),
            nn.Hardswish(inplace=True),
            nn.Dropout(p=dropout_rate),
            nn.Linear(512, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.backbone(x)

    def get_features_layer(self) -> nn.Module:
        return self.backbone.features[-1]

    def set_backbone_trainable(self, trainable: bool) -> None:
        for param in self.backbone.features.parameters():
            param.requires_grad = trainable


class CropDiseaseResNet50(BaseDiseaseModel):
    """ResNet50 heavyweight transfer learning candidate."""

    architecture_name = "ResNet50"

    def __init__(
        self,
        num_classes: int = 38,
        pretrained: bool = False,
        dropout_rate: float = 0.3,
        freeze_base: bool = False,
    ):
        super().__init__()
        self.num_classes = num_classes
        weights = ResNet50_Weights.DEFAULT if pretrained else None
        self.backbone = resnet50(weights=weights)

        if freeze_base:
            self.set_backbone_trainable(False)

        in_features = self.backbone.fc.in_features
        self.backbone.fc = nn.Sequential(
            nn.Dropout(p=dropout_rate),
            nn.Linear(in_features, 512),
            nn.BatchNorm1d(512),
            nn.ReLU(inplace=True),
            nn.Dropout(p=dropout_rate / 2.0),
            nn.Linear(512, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.backbone(x)

    def get_features_layer(self) -> nn.Module:
        return self.backbone.layer4[-1]

    def set_backbone_trainable(self, trainable: bool) -> None:
        for name, param in self.backbone.named_parameters():
            if not name.startswith("fc."):
                param.requires_grad = trainable


def infer_architecture_from_state_dict(state_dict: dict) -> str:
    """Inspect checkpoint tensor keys to accurately determine backbone architecture."""
    keys = list(state_dict.keys())
    stripped = [k[len("backbone."):] if k.startswith("backbone.") else k for k in keys]

    if any(k.startswith("layer4.") or k.startswith("fc.") for k in stripped):
        return "resnet50"
    if any(k.startswith("classifier.5.") or k.startswith("classifier.2.") for k in stripped):
        return "efficientnet_b0"
    if any(k.startswith("classifier.3.") for k in stripped):
        return "mobilenet_v3_large"
    if any(k.startswith("features.18.") for k in stripped) or any(k == "classifier.1.weight" for k in stripped):
        return "mobilenet_v2"
    return "efficientnet_b0"


def build_disease_model(
    num_classes: int = 38,
    pretrained: bool = False,
    dropout_rate: float = 0.3,
    freeze_base: bool = False,
    architecture: str = "efficientnet_b0",
    state_dict: Optional[dict] = None,
) -> BaseDiseaseModel:
    """Factory function to build and configure the disease classification model."""
    arch = (architecture or "efficientnet_b0").lower().strip()

    if arch == "auto":
        arch = infer_architecture_from_state_dict(state_dict) if state_dict else "efficientnet_b0"

    if arch in ("efficientnet", "efficientnet_b0", "efficientnet-b0"):
        return CropDiseaseEfficientNet(
            num_classes=num_classes,
            pretrained=pretrained,
            dropout_rate=dropout_rate,
            freeze_base=freeze_base,
        )
    if arch in ("mobilenet_v3", "mobilenetv3", "mobilenet_v3_large", "mobilenetv3-large"):
        return CropDiseaseMobileNetV3(
            num_classes=num_classes,
            pretrained=pretrained,
            dropout_rate=dropout_rate,
            freeze_base=freeze_base,
        )
    if arch in ("resnet50", "resnet-50"):
        return CropDiseaseResNet50(
            num_classes=num_classes,
            pretrained=pretrained,
            dropout_rate=dropout_rate,
            freeze_base=freeze_base,
        )
    if arch in ("mobilenet", "mobilenetv2", "mobilenet_v2"):
        return CropDiseaseMobileNet(num_classes=num_classes)

    raise ValueError(f"Unsupported disease model architecture: '{architecture}'")
