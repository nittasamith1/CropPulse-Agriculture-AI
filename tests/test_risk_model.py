"""
tests/test_risk_model.py – Unit & API tests for the Supervised ML Disease Risk Pipeline
Verifies preprocessing, model loading, RiskModelNotAvailableError handling,
probability calibration bounds, Low/Medium/High tiers, and API contract.
"""

import pytest
from unittest.mock import AsyncMock, patch
from ai_models.risk_model.preprocessing import probability_to_risk_tier
from backend.ai.risk.model_manager import RiskModelManager, risk_model_manager
from backend.ai.risk.predictor import RiskPredictor, RiskModelNotAvailableError
from backend.services.risk_service import RiskService


def test_probability_to_risk_tier_thresholds():
    assert probability_to_risk_tier(0.05) == "Low"
    assert probability_to_risk_tier(0.299) == "Low"
    assert probability_to_risk_tier(0.30) == "Medium"
    assert probability_to_risk_tier(0.649) == "Medium"
    assert probability_to_risk_tier(0.65) == "High"
    assert probability_to_risk_tier(0.95) == "High"


def test_risk_model_manager_missing_file():
    manager = RiskModelManager()
    orig_path = manager.model_path
    orig_loaded = manager.is_loaded
    orig_pipe = manager.pipeline
    try:
        manager.model_path = "nonexistent_risk_model.pkl"
        manager.is_loaded = False
        manager.pipeline = None
        assert manager.load_model() is False
        assert manager.get_pipeline() is None
    finally:
        manager.model_path = orig_path
        manager.is_loaded = orig_loaded
        manager.pipeline = orig_pipe


def test_missing_risk_model_raises_safely():
    class EmptyManager:
        def get_pipeline(self):
            return None

    predictor = RiskPredictor(manager=EmptyManager())
    with pytest.raises(RiskModelNotAvailableError):
        predictor.predict(temperature=25.0, humidity=80.0, rainfall=5.0, month=6)


def test_real_risk_model_prediction_and_crop_scope():
    assert risk_model_manager.load_model() is True
    predictor = RiskPredictor(manager=risk_model_manager)

    # Supported crop: Grapevine
    res_grape = predictor.predict(
        temperature=23.5,
        humidity=78.0,
        rainfall=2.5,
        month=6,
        crop_type="Grapevine",
    )
    assert res_grape["is_supported_crop"] is True
    assert res_grape["crop_scope_warning"] is None
    assert res_grape["risk_level"] in ("Low", "Medium", "High")
    assert 0.0 <= res_grape["disease_probability"] <= 1.0
    assert 0 <= res_grape["risk_score"] <= 100
    assert abs(
        res_grape["probabilities"]["no_disease_probability"]
        + res_grape["probabilities"]["disease_risk_probability"]
        - 1.0
    ) < 0.01
    assert len(res_grape["contributing_factors"]) >= 1

    # Unsupported crop should emit explicit scope warning instead of pretending multi-crop training
    res_tomato = predictor.predict(
        temperature=23.5,
        humidity=78.0,
        rainfall=2.5,
        month=6,
        crop_type="Tomato",
    )
    assert res_tomato["is_supported_crop"] is False
    assert res_tomato["crop_scope_warning"] is not None
    assert "Grapevine" in res_tomato["crop_scope_warning"]


@pytest.mark.asyncio
async def test_risk_service_predict_disease_risk():
    service = RiskService()
    res = await service.predict_disease_risk(
        temperature=10.0,
        humidity=50.0,
        rainfall=0.0,
        month=1,
        crop_type="Grapevine",
        user_id="user-test",
    )
    assert res["assessment_id"].startswith("risk")
    assert res["user_id"] == "user-test"
    assert res["risk_level"] in ("Low", "Medium", "High")


def test_risk_api_endpoint_predict(client):
    res = client.post(
        "/api/v1/risk/predict",
        json={
            "crop_type": "Grapevine",
            "temperature": 24.0,
            "humidity": 75.0,
            "rainfall": 1.2,
            "month": 6,
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["risk_level"] in ("Low", "Medium", "High")
    assert "disease_probability" in data
    assert "contributing_factors" in data


def test_risk_weather_by_coordinates(client, monkeypatch):
    class _Resp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError("HTTP error")

        def json(self):
            return self._payload

    class _MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, params=None, timeout=None):
            if "forecast" in url:
                return _Resp(
                    200,
                    {
                        "latitude": 16.3067,
                        "longitude": 80.4365,
                        "timezone": "Asia/Kolkata",
                        "current": {
                            "time": "2026-07-15T10:30",
                            "temperature_2m": 29.4,
                            "relative_humidity_2m": 82,
                            "precipitation": 1.2,
                            "rain": 1.2,
                            "weather_code": 61,
                        },
                        "daily": {"precipitation_sum": [6.4]},
                    },
                )
            return _Resp(
                200,
                {
                    "city": "Guntur",
                    "principalSubdivision": "Andhra Pradesh",
                    "countryName": "India",
                },
            )

    monkeypatch.setattr("backend.services.weather_service.httpx.AsyncClient", _MockAsyncClient)
    res = client.get("/api/v1/risk/weather?lat=16.3067&lon=80.4365")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["location_name"] == "Guntur, Andhra Pradesh, India"
    assert data["temperature"] == 29.4
    assert data["humidity"] == 82.0
    assert data["rainfall"] == 6.4
    assert data["month"] == 7
    assert data["weather_label"] == "Light Rain"


def test_risk_weather_by_location_name_and_validation(client, monkeypatch):
    class _Resp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError("HTTP error")

        def json(self):
            return self._payload

    class _MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, params=None, timeout=None):
            if "geocoding" in url:
                return _Resp(
                    200,
                    {
                        "results": [
                            {
                                "name": "Nashik",
                                "admin1": "Maharashtra",
                                "country": "India",
                                "latitude": 19.9975,
                                "longitude": 73.7898,
                            }
                        ]
                    },
                )
            return _Resp(
                200,
                {
                    "latitude": 19.9975,
                    "longitude": 73.7898,
                    "timezone": "Asia/Kolkata",
                    "current": {
                        "time": "2026-08-03T14:00",
                        "temperature_2m": 25.1,
                        "relative_humidity_2m": 88,
                        "precipitation": 4.0,
                        "weather_code": 63,
                    },
                    "daily": {"precipitation_sum": [12.5]},
                },
            )

    monkeypatch.setattr("backend.services.weather_service.httpx.AsyncClient", _MockAsyncClient)
    res = client.get("/api/v1/risk/weather?location=Nashik,%20Maharashtra")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["location_name"] == "Nashik, Maharashtra, India"
    assert data["temperature"] == 25.1
    assert data["humidity"] == 88.0
    assert data["rainfall"] == 12.5
    assert data["month"] == 8

    # Partial coords rejected cleanly
    bad = client.get("/api/v1/risk/weather?lat=19.99")
    assert bad.status_code == 400

    # Missing both coords & location when test_user has no district/state
    missing = client.get("/api/v1/risk/weather")
    assert missing.status_code == 400


def test_risk_weather_auto_ip_fallback(client, monkeypatch):
    class _Resp:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError("HTTP error")

        def json(self):
            return self._payload

    class _MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, params=None, timeout=None):
            if "ipwho.is" in url:
                assert "61.3.224.61" in url
                return _Resp(
                    200,
                    {
                        "success": True,
                        "city": "Hyderabad",
                        "region": "Telangana",
                        "country": "India",
                        "latitude": 17.385,
                        "longitude": 78.4867,
                    },
                )
            return _Resp(
                200,
                {
                    "latitude": 17.385,
                    "longitude": 78.4867,
                    "timezone": "Asia/Kolkata",
                    "current": {
                        "time": "2026-09-10T11:00",
                        "temperature_2m": 30.2,
                        "relative_humidity_2m": 74,
                        "precipitation": 0.5,
                        "weather_code": 2,
                    },
                    "daily": {"precipitation_sum": [1.8]},
                },
            )

    monkeypatch.setattr("backend.services.weather_service.httpx.AsyncClient", _MockAsyncClient)
    res = client.get("/api/v1/risk/weather?auto=true", headers={"X-Forwarded-For": "61.3.224.61"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["location_name"] == "Hyderabad, Telangana, India"
    assert data["temperature"] == 30.2
    assert data["humidity"] == 74.0
    assert data["rainfall"] == 1.8
