"""
CropPulse – Phase 7 PostgreSQL Migration, Storage & End-to-End Persistence Tests
Verifies:
- URL normalization for Neon pooled & unpooled Postgres URLs
- Managed local file storage (save/read/delete, path-traversal block, /files endpoint)
- End-to-end Auth -> Risk -> Disease -> History -> Report -> Assistant Session persistence
"""

import io
import uuid

import pytest
from PIL import Image
from fastapi.testclient import TestClient

from backend.main import app
from backend.config import Settings, settings
from backend.db.session import db_manager
from backend.services.storage_service import LocalFileStorageService


def test_postgres_url_normalization():
    assert Settings._normalize_postgres_url("postgres://u:p@host/db?sslmode=require").startswith(
        "postgresql+psycopg://"
    )
    assert Settings._normalize_postgres_url("postgresql://u:p@host/db?sslmode=require").startswith(
        "postgresql+psycopg://"
    )
    assert Settings._normalize_postgres_url("postgresql+psycopg://u:p@host/db").startswith(
        "postgresql+psycopg://"
    )


@pytest.mark.asyncio
async def test_local_file_storage_roundtrip_and_traversal_guard(tmp_path):
    store = LocalFileStorageService(base_dir=str(tmp_path))
    url = await store.save_file(b"hello-leaf", "leaf.jpg", "image/jpeg", {"user_id": "u1"})
    assert url.startswith("/api/v1/files/")

    file_id = url.rsplit("/", 1)[-1]
    data, name, ctype = await store.read_file(file_id)
    assert data == b"hello-leaf"
    assert name == "leaf.jpg"
    assert ctype == "image/jpeg"

    # Simulate ephemeral container disk wipe; read_file must recover from SQL StoredFileORM
    for f in tmp_path.glob(f"{file_id}.*"):
        f.unlink()
    recovered_data, recovered_name, recovered_type = await store.read_file(file_id)
    assert recovered_data == b"hello-leaf"
    assert recovered_name == "leaf.jpg"
    assert recovered_type == "image/jpeg"

    with pytest.raises(ValueError):
        await store.read_file("../secret")

    assert await store.delete_file(file_id) is True
    assert await store.delete_file(file_id) is False


def test_end_to_end_sql_auth_risk_disease_history_and_chat(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    db_manager.init_schema()

    unique_email = f"farmer_{uuid.uuid4().hex[:8]}@croppulse.ai"
    password = "StrongPassword123!"

    with TestClient(app) as client:
        # 1. Register & Login
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "email": unique_email,
                "password": password,
                "name": "Phase7 Farmer",
                "role": "farmer",
            },
        )
        assert reg.status_code == 201, reg.text

        login = client.post(
            "/api/v1/auth/login",
            json={"email": unique_email, "password": password},
        )
        assert login.status_code == 200, login.text
        tokens = login.json()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        # 2. Check /me
        me = client.get("/api/v1/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["email"] == unique_email

        # 3. Predict risk & verify /history/risk persistence
        risk_res = client.post(
            "/api/v1/risk/predict",
            json={
                "temperature": 25.0,
                "humidity": 82.0,
                "rainfall": 4.0,
                "month": 6,
                "crop_type": "Grapevine",
            },
            headers=headers,
        )
        assert risk_res.status_code == 200, risk_res.text

        risk_hist = client.get("/api/v1/history/risk", headers=headers)
        assert risk_hist.status_code == 200
        assert risk_hist.json()["total"] >= 1

        # 4. Detect leaf disease -> fetch stored image -> history -> diagnosis report
        img = Image.new("RGB", (224, 224), color=(34, 139, 34))
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        buf.seek(0)

        det = client.post(
            "/api/v1/disease/detect",
            files={"file": ("leaf.jpg", buf, "image/jpeg")},
            data={"crop_type": "Tomato"},
            headers=headers,
        )
        assert det.status_code == 201, det.text
        pred = det.json()
        pred_id = pred["prediction_id"]

        file_res = client.get(pred["image_url"])
        assert file_res.status_code == 200
        assert file_res.headers["content-type"] == "image/jpeg"

        hist = client.get("/api/v1/history", headers=headers)
        assert hist.status_code == 200
        assert hist.json()["total"] >= 1

        report = client.get(f"/api/v1/history/report/{pred_id}", headers=headers)
        assert report.status_code == 200
        assert report.json()["prediction_id"] == pred_id

        # 5. Assistant chat linked to prediction -> persisted session retrieval
        chat = client.post(
            "/api/v1/assistant/chat",
            json={
                "query": "What should I do next for this crop?",
                "diagnosis_id": pred_id,
            },
            headers=headers,
        )
        assert chat.status_code == 200, chat.text
        sess_id = chat.json()["session_id"]

        sessions = client.get("/api/v1/assistant/sessions", headers=headers)
        assert sessions.status_code == 200
        assert any(s["session_id"] == sess_id for s in sessions.json()["sessions"])

        sess_detail = client.get(f"/api/v1/assistant/sessions/{sess_id}", headers=headers)
        assert sess_detail.status_code == 200
        assert len(sess_detail.json()["messages"]) == 2
