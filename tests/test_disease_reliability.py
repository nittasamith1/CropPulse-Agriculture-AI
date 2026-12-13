"""
CropPulse – Phase 4 Disease Reliability, Quality Gating & Grad-CAM Tests
Verifies image quality checks (resolution, blur, non-foliage), unsupported crop &
crop mismatch gating, top-2 margin ambiguity gating, Grad-CAM cleanup/summarization,
error analysis reporting, and end-to-end API reliability behavior.
"""

import io
import os
from unittest.mock import MagicMock
from types import SimpleNamespace

import numpy as np
import pytest
import torch
from PIL import Image, ImageFilter
from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient

from backend.main import app
from backend.config import settings
from backend.dependencies import get_current_user
from backend.utils.validators import validate_image_upload
from backend.ai.disease.preprocessing import assess_image_quality
from backend.ai.disease.predictor import DiseasePredictor
from backend.ai.disease.model import build_disease_model
from backend.ai.disease.model_manager import DISEASE_CLASSES
from backend.ai.disease.explainability import GradCAM
from ai_models.disease_model.error_analysis import run_error_analysis
from ai_models.disease_model.prepare_20_crops import inspect_20_crop_dataset, prune_non_target_crops
from ai_models.disease_model.dataset_quality import (
    create_grouped_splits,
    scan_and_clean_dataset,
)
from ai_models.disease_model.calibration import (
    compute_calibration_metrics,
    compute_selective_risk_coverage,
    fit_temperature_scaling,
)
from ai_models.disease_model.field_validation import (
    FIELD_MANIFEST_COLUMNS,
    evaluate_external_validation,
    validate_field_manifest,
)


def _pil_to_bytes(img: Image.Image, fmt: str = "JPEG") -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_textured_leaf(size=(224, 224)) -> Image.Image:
    """Create a synthetic green leaf image with crisp vein-like edges."""
    rng = np.random.default_rng(42)
    arr = np.zeros((size[1], size[0], 3), dtype=np.uint8)
    arr[:, :, 0] = 35
    arr[:, :, 1] = 140
    arr[:, :, 2] = 40
    # Add sharp high-frequency checkerboard/vein texture so Laplacian variance is high
    for i in range(0, size[1], 8):
        arr[i:i + 2, :, 1] = 200
        arr[i:i + 2, :, 0] = 90
    for j in range(0, size[0], 12):
        arr[:, j:j + 2, 1] = 95
    noise = rng.integers(-12, 13, size=arr.shape, dtype=np.int16)
    arr = np.clip(arr.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


def _mock_manager_with_logits(logits_tensor: torch.Tensor):
    mock_model = MagicMock()
    mock_model.return_value = logits_tensor
    mock_model.get_features_layer.return_value = torch.nn.Conv2d(3, 8, kernel_size=3)

    manager = MagicMock()
    manager.get_model.return_value = mock_model
    manager.classes = DISEASE_CLASSES
    manager.device = "cpu"
    manager.architecture = "EfficientNet-B0"
    manager.version = "EfficientNet-B0 (Phase4-Test)"
    return manager


@pytest.mark.asyncio
async def test_reject_tiny_image_under_64px():
    tiny_img = Image.new("RGB", (32, 32), color=(40, 150, 45))
    raw = _pil_to_bytes(tiny_img)
    upload = UploadFile(
        filename="tiny.jpg",
        file=io.BytesIO(raw),
        headers={"content-type": "image/jpeg"},
    )
    with pytest.raises(HTTPException) as exc:
        await validate_image_upload(upload)
    assert exc.value.status_code == 400
    assert "small" in exc.value.detail.lower()


def test_blurry_leaf_image_gated_uncertain():
    sharp_leaf = _make_textured_leaf()
    assert assess_image_quality(sharp_leaf)["is_blurry"] is False

    blurry_leaf = sharp_leaf.filter(ImageFilter.GaussianBlur(radius=6))
    quality = assess_image_quality(blurry_leaf)
    assert quality["is_blurry"] is True
    assert quality["quality_passed"] is False

    # Even with very high mock confidence on a diseased class, blur forces UNCERTAIN
    logits = torch.full((1, len(DISEASE_CLASSES)), -10.0)
    tomato_eb_idx = DISEASE_CLASSES.index("Tomato___Early_blight")
    logits[0, tomato_eb_idx] = 10.0

    predictor = DiseasePredictor(manager=_mock_manager_with_logits(logits))
    res = predictor.predict(_pil_to_bytes(blurry_leaf), generate_explanation=True)

    assert res["prediction_status"] == "UNCERTAIN"
    assert res["severity"] == "uncertain"
    assert res["is_healthy"] is False
    assert res["explanation_available"] is False
    assert "blurry" in res["uncertainty_reason"].lower()


def test_non_foliage_image_gated_uncertain():
    # High-contrast textured bright blue/magenta non-plant image
    rng = np.random.default_rng(7)
    arr = np.zeros((224, 224, 3), dtype=np.uint8)
    arr[:, :, 0] = 210
    arr[:, :, 1] = 20
    arr[:, :, 2] = 230
    arr[::6, :, :] = 15
    noise = rng.integers(-10, 11, size=arr.shape, dtype=np.int16)
    arr = np.clip(arr.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    non_leaf = Image.fromarray(arr)

    quality = assess_image_quality(non_leaf)
    assert quality["is_likely_non_leaf"] is True
    assert quality["quality_passed"] is False

    logits = torch.full((1, len(DISEASE_CLASSES)), -10.0)
    logits[0, 0] = 10.0

    predictor = DiseasePredictor(manager=_mock_manager_with_logits(logits))
    res = predictor.predict(_pil_to_bytes(non_leaf), generate_explanation=False)

    assert res["prediction_status"] == "UNCERTAIN"
    assert res["is_healthy"] is False
    assert "leaf" in res["uncertainty_reason"].lower()


def test_unsupported_crop_hint_gated_uncertain():
    leaf = _make_textured_leaf()
    logits = torch.full((1, len(DISEASE_CLASSES)), -10.0)
    logits[0, DISEASE_CLASSES.index("Tomato___Early_blight")] = 10.0

    predictor = DiseasePredictor(manager=_mock_manager_with_logits(logits))

    # Outside the 20-crop catalog
    res_outside = predictor.predict(_pil_to_bytes(leaf), crop_hint="Pineapple", generate_explanation=False)
    assert res_outside["is_supported_crop"] is False
    assert res_outside["prediction_status"] == "UNCERTAIN"
    assert res_outside["crop_warning"] is not None
    assert "outside croppulse's 4 priority crops" in res_outside["crop_warning"].lower()

    # Inside the priority catalog, but not yet trained in the baseline checkpoint
    res_untrained = predictor.predict(_pil_to_bytes(leaf), crop_hint="Paddy", generate_explanation=False)
    assert res_untrained["is_supported_crop"] is False
    assert res_untrained["prediction_status"] == "UNCERTAIN"
    assert res_untrained["crop_warning"] is not None
    assert "farm helper" in res_untrained["crop_warning"].lower()
    # Must never show raw mismatched class like "Apple – Black rot" on untrained Paddy
    assert "apple" not in res_untrained["disease_name"].lower()
    assert "paddy" in res_untrained["disease_name"].lower()


def test_crop_scoped_normalization_eliminates_potato_interference_on_tomato():
    leaf = _make_textured_leaf()
    logits = torch.full((1, len(DISEASE_CLASSES)), -10.0)
    # Raw logits split between Potato___Early_blight (~55%) and Tomato___Early_blight (~45%)
    logits[0, DISEASE_CLASSES.index("Potato___Early_blight")] = 5.2
    logits[0, DISEASE_CLASSES.index("Tomato___Early_blight")] = 5.0
    logits[0, DISEASE_CLASSES.index("Tomato___healthy")] = 1.0

    predictor = DiseasePredictor(manager=_mock_manager_with_logits(logits))
    res = predictor.predict(_pil_to_bytes(leaf), crop_hint="Tomato", generate_explanation=False)

    assert res["prediction_status"] == "DISEASE_DETECTED"
    assert res["disease_class_key"] == "Tomato___Early_blight"
    assert res["confidence"] > 0.90


def test_low_quality_dim_and_lowres_leaf_auto_enhanced():
    # Low-resolution (96x96) and dim (darkened) leaf photo should be enhanced and pass quality check
    sharp_leaf = _make_textured_leaf(size=(96, 96))
    dim_arr = (np.array(sharp_leaf, dtype=np.float32) * 0.45).astype(np.uint8)
    dim_lowres = Image.fromarray(dim_arr)

    quality = assess_image_quality(dim_lowres)
    assert quality["enhancement_applied"] is True
    assert quality["quality_passed"] is True
    assert quality["enhancement_note"] is not None

    logits = torch.full((1, len(DISEASE_CLASSES)), -10.0)
    logits[0, DISEASE_CLASSES.index("Corn_(maize)___Common_rust_")] = 10.0
    predictor = DiseasePredictor(manager=_mock_manager_with_logits(logits))
    res = predictor.predict(_pil_to_bytes(dim_lowres), crop_hint="Maize", generate_explanation=False)

    assert res["crop"] == "Maize"
    assert res["prediction_status"] == "DISEASE_DETECTED"
    assert res["image_quality"]["enhancement_applied"] is True


def test_prepare_20_crops_audit_and_prune(tmp_path):
    data_dir = tmp_path / "dataset"
    for cls_name in ["Paddy___Leaf_blast", "Tomato___healthy", "Apple___Apple_scab"]:
        d = data_dir / cls_name
        d.mkdir(parents=True)
        _make_textured_leaf(size=(64, 64)).save(d / "leaf.jpg")

    before = inspect_20_crop_dataset(str(data_dir))
    assert before["covered_crops"] == ["Paddy", "Tomato"]
    assert len(before["non_target_folders"]) == 1

    removed = prune_non_target_crops(str(data_dir))
    assert removed == 1
    after = inspect_20_crop_dataset(str(data_dir))
    assert len(after["non_target_folders"]) == 0


def test_dataset_quality_dedup_and_grouped_splits(tmp_path):
    data_dir = tmp_path / "clean_ds"
    for cls_name, seed_base in [("Paddy___Leaf_blast", 10), ("Tomato___Early_blight", 50)]:
        cls_dir = data_dir / cls_name
        cls_dir.mkdir(parents=True)
        for s in range(6):
            rng = np.random.default_rng(seed_base + s)
            arr = rng.integers(20, 230, size=(72, 72, 3), dtype=np.uint8)
            Image.fromarray(arr).save(cls_dir / f"plant{s}_shot1.jpg")
        # Save exact duplicate and near-duplicate augmented shot of plant0
        orig_path = cls_dir / "plant0_shot1.jpg"
        with open(orig_path, "rb") as f:
            (cls_dir / "plant0_exact_dup.jpg").write_bytes(f.read())
        Image.open(orig_path).save(cls_dir / "plant0_shot1_aug.jpg")
        # Save corrupted unreadable file
        (cls_dir / "corrupt.jpg").write_bytes(b"broken")

    scan = scan_and_clean_dataset(str(data_dir), audit_output_path=None)
    audit = scan["audit"]
    assert audit["corrupted_excluded_count"] == 2
    assert audit["exact_duplicates_removed_count"] == 2

    records = scan["records"]
    tr, va, te = create_grouped_splits(records, seed=42)
    tr_groups = {records[i]["group_id"] for i in tr}
    va_groups = {records[i]["group_id"] for i in va}
    te_groups = {records[i]["group_id"] for i in te}
    assert tr_groups.isdisjoint(va_groups)
    assert tr_groups.isdisjoint(te_groups)
    assert va_groups.isdisjoint(te_groups)


def test_temperature_scaling_calibration_and_external_validation(tmp_path):
    torch.manual_seed(0)
    logits = torch.tensor([
        [4.0, 0.2, 0.1],
        [0.1, 4.2, 0.2],
        [0.2, 0.1, 4.5],
        [3.5, 2.8, 0.1],
        [2.5, 3.0, 0.1],
        [0.1, 2.9, 2.6],
    ])
    targets = torch.tensor([0, 1, 2, 1, 1, 2])
    cal = fit_temperature_scaling(logits, targets)
    assert cal["temperature"] > 0.2
    assert 0.0 <= cal["after_scaling"]["ece"] <= 1.0
    assert 0.0 <= cal["after_scaling"]["brier_score"] <= 2.0

    curve = compute_selective_risk_coverage(logits, targets, temperature=cal["temperature"])
    assert len(curve) == 9
    assert all(0.0 <= row["coverage"] <= 1.0 for row in curve)

    # External validation harness with one known class and one unknown/OOD class
    ext_dir = tmp_path / "ext"
    for cls_name in ["Tomato___Early_blight", "Unknown_Crop___Mystery_Spot"]:
        d = ext_dir / cls_name
        d.mkdir(parents=True)
        _make_textured_leaf(size=(96, 96)).save(d / "field1.jpg")

    model = build_disease_model(num_classes=2, pretrained=False, architecture="mobilenet_v3_large")
    ckpt_path = tmp_path / "cal_model.pth"
    torch.save({
        "architecture": "mobilenet_v3_large",
        "classes": ["Apple___healthy", "Tomato___Early_blight"],
        "temperature": 1.25,
        "state_dict": model.state_dict(),
    }, ckpt_path)

    report = evaluate_external_validation(
        checkpoint_path=str(ckpt_path),
        external_data_dir=str(ext_dir),
        confidence_threshold=0.99,  # force uncertain on random untrained weights
        output_path=None,
    )
    assert report["known_class_evaluation"]["total_known_samples"] == 1
    assert report["unknown_ood_evaluation"]["total_unknown_samples"] == 1
    assert report["unknown_ood_evaluation"]["ood_rejection_rate"] == 1.0


def test_field_validation_manifest_checker(tmp_path):
    img_path = tmp_path / "rice_field_01.jpg"
    _make_textured_leaf(size=(96, 96)).save(img_path)
    manifest = tmp_path / "field_validation_manifest.csv"
    with open(manifest, "w", encoding="utf-8", newline="") as f:
        f.write(",".join(FIELD_MANIFEST_COLUMNS) + "\n")
        f.write("S1,PLOT_A_1,Paddy,Brown Spot,disease,flowering,true,natural_daylight,Guntur,8,rice_field_01.jpg\n")

    summary = validate_field_manifest(str(manifest))
    assert summary["total_samples"] == 1
    assert summary["expert_verified_rate"] == 1.0
    assert summary["missing_image_paths_count"] == 0


def test_crop_mismatch_gated_uncertain():
    leaf = _make_textured_leaf()
    logits = torch.full((1, len(DISEASE_CLASSES)), -10.0)
    logits[0, DISEASE_CLASSES.index("Potato___Early_blight")] = 10.0

    predictor = DiseasePredictor(manager=_mock_manager_with_logits(logits))
    res = predictor.predict(_pil_to_bytes(leaf), crop_hint="Tomato", generate_explanation=False)

    assert res["is_supported_crop"] is True
    assert res["crop_mismatch"] is True
    assert res["prediction_status"] == "UNCERTAIN"
    assert "looks different" in res["crop_warning"].lower()


def test_top2_margin_ambiguity_gate(monkeypatch):
    monkeypatch.setattr(settings, "MODEL_CONFIDENCE_THRESHOLD", 0.45)

    leaf = _make_textured_leaf()
    logits = torch.full((1, len(DISEASE_CLASSES)), -20.0)
    idx1 = DISEASE_CLASSES.index("Tomato___Early_blight")
    idx2 = DISEASE_CLASSES.index("Tomato___Late_blight")
    # softmax([0.15, 0.0, ...]) -> ~0.5374 vs ~0.4626 -> margin ~0.0748 (< 0.15)
    logits[0, idx1] = 0.15
    logits[0, idx2] = 0.0

    predictor = DiseasePredictor(manager=_mock_manager_with_logits(logits))
    res = predictor.predict(_pil_to_bytes(leaf), crop_hint="Tomato", generate_explanation=False)

    assert res["confidence"] >= 0.45
    assert res["confidence_margin"] < 0.15
    assert res["prediction_status"] == "UNCERTAIN"
    assert "similar" in res["uncertainty_reason"].lower()


def test_gradcam_validation_summary_and_hook_cleanup():
    model = build_disease_model(num_classes=4, pretrained=False, architecture="mobilenet_v3_large")
    with pytest.raises(ValueError):
        GradCAM(model=model, target_layer=None)

    cam = GradCAM(model=model, target_layer=model.get_features_layer())
    x = torch.randn(1, 3, 224, 224)
    heatmap = cam.generate_heatmap(x, class_idx=0)
    assert heatmap.ndim == 2
    assert float(heatmap.min()) >= 0.0
    assert float(heatmap.max()) <= 1.0 + 1e-5

    summary = cam.summarize_heatmap(heatmap)
    assert "focus_coverage_pct" in summary
    assert 0.0 <= summary["peak_x_norm"] <= 1.0
    assert 0.0 <= summary["peak_y_norm"] <= 1.0

    cam.close()
    assert cam._fwd_handle is None
    assert cam._bwd_handle is None


def test_error_analysis_report_generation(tmp_path):
    data_dir = tmp_path / "dataset"
    classes = ["Apple___healthy", "Tomato___Early_blight"]
    for cls_name in classes:
        cls_dir = data_dir / cls_name
        cls_dir.mkdir(parents=True)
        for i in range(6):
            img = _make_textured_leaf(size=(64, 64))
            img.save(cls_dir / f"sample_{i}.jpg")

    model = build_disease_model(num_classes=2, pretrained=False, architecture="mobilenet_v3_large")
    ckpt_path = tmp_path / "temp_model.pth"
    torch.save({"architecture": "mobilenet_v3_large", "state_dict": model.state_dict()}, ckpt_path)

    out_dir = tmp_path / "error_out"
    report = run_error_analysis(
        checkpoint_path=str(ckpt_path),
        data_dir=str(data_dir),
        output_dir=str(out_dir),
        confidence_threshold=0.65,
    )

    assert report["total_samples"] >= 1
    assert 0.0 <= report["raw_accuracy"] <= 1.0
    assert 0.0 <= report["gated_coverage"] <= 1.0
    assert (out_dir / "error_analysis_report.json").exists()


def test_api_detect_unsupported_crop_returns_uncertain():
    async def _override_user():
        return {
            "uid": "phase4-reliability-user",
            "email": "farmer@croppulse.local",
            "name": "Test Farmer",
            "role": "farmer",
            "total_predictions": 0,
            "is_active": True,
        }

    app.dependency_overrides[get_current_user] = _override_user
    try:
        sample_path = "datasets/disease/sample_leaf.jpg"
        if os.path.exists(sample_path):
            with open(sample_path, "rb") as f:
                image_bytes = f.read()
        else:
            image_bytes = _pil_to_bytes(_make_textured_leaf())

        with TestClient(app) as client:
            response = client.post(
                "/api/v1/disease/detect",
                files={"file": ("sample_leaf.jpg", io.BytesIO(image_bytes), "image/jpeg")},
                data={"crop_type": "Pineapple"},
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 201
    payload = response.json()
    assert payload["success"] is True
    assert payload["is_supported_crop"] is False
    assert payload["prediction_status"] == "UNCERTAIN"
    assert payload["crop_warning"] is not None
