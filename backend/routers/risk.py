"""
CropPulse – Crop Disease Risk Router
GET  /api/v1/risk/weather  – Automatic live weather lookup by GPS or place name
POST /api/v1/risk/predict  – Supervised ML environmental crop disease risk prediction
POST /api/v1/risk/evaluate – Backward-compatible alias
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address

from backend.dependencies import get_current_user
from backend.services.risk_service import risk_service
from backend.services.weather_service import WeatherLookupError, get_live_weather
from backend.ai.risk.predictor import RiskModelNotAvailableError
from backend.models.risk import (
    LiveWeatherResponse,
    RiskPredictionRequest,
    RiskPredictionResponse,
)

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)


@router.get("/weather", response_model=LiveWeatherResponse)
@limiter.limit("30/minute")
async def fetch_location_weather(
    request: Request,
    lat: Optional[float] = Query(default=None, ge=-90.0, le=90.0, description="Latitude"),
    lon: Optional[float] = Query(default=None, ge=-180.0, le=180.0, description="Longitude"),
    location: Optional[str] = Query(
        default=None,
        max_length=120,
        description="City, district, or village name (falls back to user's saved profile location)",
    ),
    auto: bool = Query(
        default=False,
        description="Fallback to client IP geolocation if neither coordinates nor place name are supplied",
    ),
    current_user: dict = Depends(get_current_user),
):
    """Fetch live temperature, humidity, rainfall, and month automatically for a location."""
    if (lat is None) != (lon is None):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Both 'lat' and 'lon' must be provided together.",
        )

    profile_loc = ", ".join(
        p.strip()
        for p in (current_user.get("district"), current_user.get("state"))
        if isinstance(p, str) and p.strip()
    )

    forwarded = request.headers.get("x-forwarded-for", "")
    client_ip = forwarded.split(",")[0].strip() if forwarded else (
        request.headers.get("x-real-ip") or (request.client.host if request.client else None)
    )

    try:
        return await get_live_weather(
            lat=lat,
            lon=lon,
            location=location,
            default_location=profile_loc or None,
            auto_detect=auto,
            client_ip=client_ip,
        )
    except WeatherLookupError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.post("/predict", response_model=RiskPredictionResponse)
@router.post("/evaluate", response_model=RiskPredictionResponse)
@limiter.limit("30/minute")
async def predict_disease_risk(
    request: Request,
    payload: RiskPredictionRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Predict environmental crop disease risk (Low / Medium / High) using the trained ML pipeline.
    """
    uid = current_user.get("uid")
    try:
        return await risk_service.predict_disease_risk(
            temperature=payload.temperature,
            humidity=payload.humidity,
            rainfall=payload.rainfall,
            month=payload.month,
            crop_type=payload.crop_type,
            user_id=uid,
        )
    except RiskModelNotAvailableError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "MODEL_NOT_AVAILABLE",
                "message": str(e),
                "instructions": "Run 'python ai_models/risk_model/train_risk_model.py' to generate risk_model.pkl.",
            },
        )
