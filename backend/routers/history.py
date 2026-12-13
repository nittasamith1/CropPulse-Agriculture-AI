"""
CropPulse – History & Diagnosis Reports Router (PostgreSQL)
GET /api/v1/history             – Paginated disease prediction history
GET /api/v1/history/risk        – Paginated ML disease risk history
GET /api/v1/history/dashboard   – Aggregated metrics for farmer dashboard
GET /api/v1/history/report/{id} – Plain-language downloadable diagnosis report
"""

import asyncio
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from backend.dependencies import get_current_user
from backend.repositories.prediction_repository import prediction_repository

router = APIRouter()


@router.get("")
@router.get("/")
async def get_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    farm_id: Optional[str] = Query(default=None),
    current_user: dict = Depends(get_current_user),
):
    """Return paginated disease prediction history."""
    uid = current_user["uid"]
    disease_items, d_total = await prediction_repository.list_disease_predictions_paginated(
        user_id=uid, farm_id=farm_id, page=page, page_size=page_size
    )
    total_pages = (d_total + page_size - 1) // max(1, page_size)

    return {
        "total": d_total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "disease_total": d_total,
        "disease_predictions": disease_items,
    }


@router.get("/risk")
async def get_risk_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):
    """Return paginated environmental crop disease risk assessments."""
    uid = current_user["uid"]
    items, total = await prediction_repository.list_risk_assessments(
        user_id=uid, page=page, page_size=page_size
    )
    total_pages = (total + page_size - 1) // max(1, page_size)
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "risk_assessments": items,
    }


@router.get("/dashboard")
async def get_dashboard_stats(current_user: dict = Depends(get_current_user)):
    """Return aggregated statistics for user dashboard concurrently."""
    uid = current_user["uid"]
    (
        (recent_disease, total_disease),
        summary,
        severity_breakdown,
        health_counts,
        monthly_disease,
    ) = await asyncio.gather(
        prediction_repository.list_disease_predictions_paginated(
            user_id=uid, page=1, page_size=5
        ),
        prediction_repository.get_analytics_summary(user_id=uid),
        prediction_repository.get_severity_breakdown(user_id=uid),
        prediction_repository.get_health_counts(user_id=uid),
        prediction_repository.get_monthly_counts(user_id=uid, months=6),
    )

    return {
        "total_disease_predictions": total_disease,
        "total_predictions": total_disease,
        "recent_disease_predictions": recent_disease,
        "top_diseases": summary.get("top_diseases", []),
        "severity_breakdown": severity_breakdown,
        "healthy_count": health_counts["healthy_count"],
        "diseased_count": health_counts["diseased_count"],
        "monthly_disease_counts": monthly_disease,
    }


@router.get("/report/{prediction_id}")
async def get_diagnosis_report(
    prediction_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Return structured, farmer-friendly diagnosis report summary for a scan."""
    doc = await prediction_repository.get_disease_prediction(prediction_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Prediction report not found.")
    if doc.get("user_id") != current_user["uid"] and current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Access denied.")

    return {
        "report_title": f"CropPulse Leaf Health Report — {doc['disease_name']}",
        "prediction_id": doc["prediction_id"],
        "created_at": doc["created_at"],
        "crop_type": doc.get("crop_type"),
        "prediction_status": doc.get("prediction_status"),
        "disease_name": doc["disease_name"],
        "confidence_percent": round(float(doc["confidence"]) * 100.0, 2),
        "severity": doc["severity"],
        "uncertainty_reason": doc.get("uncertainty_reason"),
        "crop_warning": doc.get("crop_warning"),
        "quality_warning": doc.get("quality_warning"),
        "treatments": doc.get("treatments", []),
        "prevention_tips": doc.get("prevention_tips", []),
        "organic_remedies": doc.get("organic_remedies", []),
        "explanation_available": doc.get("explanation_available", False),
        "image_url": doc.get("image_url"),
        "model_architecture": doc.get("model_architecture"),
    }
