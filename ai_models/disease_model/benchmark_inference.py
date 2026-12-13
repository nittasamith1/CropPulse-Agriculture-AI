"""
CropPulse – Disease Model Architecture Hardware & Latency Profiler
Benchmarks parameter count, serialized size, Grad-CAM hook compatibility, and CPU inference latency
across EfficientNet-B0, MobileNetV3-Large, ResNet50, and the retained MobileNetV2 checkpoint.
"""

import io
import json
import os
import sys
import time

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import torch
from backend.ai.disease.model import build_disease_model
from backend.ai.disease.model_manager import disease_model_manager


def profile_architecture(arch: str, runs: int = 10) -> dict:
    model = build_disease_model(num_classes=38, pretrained=False, architecture=arch)
    model.eval()
    params = sum(p.numel() for p in model.parameters())

    buf = io.BytesIO()
    torch.save(model.state_dict(), buf)
    size_mb = round(len(buf.getvalue()) / (1024 * 1024), 2)

    dummy = torch.randn(1, 3, 224, 224)
    # Warmup
    with torch.inference_mode():
        _ = model(dummy)

    latencies = []
    with torch.inference_mode():
        for _ in range(runs):
            t0 = time.perf_counter()
            out = model(dummy)
            latencies.append((time.perf_counter() - t0) * 1000.0)

    assert out.shape == (1, 38)
    assert model.get_features_layer() is not None

    return {
        "architecture": getattr(model, "architecture_name", arch),
        "arch_key": arch,
        "total_parameters": int(params),
        "checkpoint_size_mb": size_mb,
        "avg_cpu_inference_ms": round(sum(latencies) / len(latencies), 2),
        "min_cpu_inference_ms": round(min(latencies), 2),
        "gradcam_target_layer": model.get_features_layer().__class__.__name__,
    }


def main():
    os.makedirs("ai_models/saved_models", exist_ok=True)
    profiles = [
        profile_architecture("efficientnet_b0"),
        profile_architecture("mobilenet_v3_large"),
        profile_architecture("resnet50"),
        profile_architecture("mobilenet_v2"),
    ]

    disease_model_manager.load_model()
    active_meta = disease_model_manager.get_metadata()

    report = {
        "device": "cpu",
        "note": (
            "Measures real CPU inference latency, parameter count, and checkpoint size. "
            "Classification accuracy benchmarks require placing the full PlantVillage dataset "
            "under datasets/disease/dataset/ and running train.py --compare-all."
        ),
        "active_checkpoint_metadata": active_meta,
        "architecture_profiles": profiles,
    }

    out_path = "ai_models/saved_models/disease_architecture_profile.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("=== Disease Model CPU Architecture Profile ===")
    for p in profiles:
        print(
            f"  {p['architecture']:18s} | Params: {p['total_parameters']:,} | "
            f"Size: {p['checkpoint_size_mb']} MB | CPU Latency: {p['avg_cpu_inference_ms']} ms/img"
        )
    print(f"Active checkpoint loaded: {active_meta['architecture']} ({active_meta['weights_path']})")
    print(f"Saved report -> {out_path}")


if __name__ == "__main__":
    main()
