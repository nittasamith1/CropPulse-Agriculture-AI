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


def test_clear_history_and_db_cleanup_isolation(tmp_path, monkeypatch):
    """
    Verify single-item deletion, scoped clear-history cleanup, orphan StoredFileORM +
    expired token purge, total_predictions reset, and strict per-user isolation.
    """
    import os
    from datetime import datetime, timedelta, timezone
    from backend.db.models import RefreshTokenORM, StoredFileORM, UserORM
    from backend.services.storage_service import local_storage_service

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    storage_dir = str(tmp_path / "storage_cleanup")
    os.makedirs(storage_dir, exist_ok=True)
    monkeypatch.setattr(local_storage_service, "base_dir", storage_dir)

    with TestClient(app) as client:
        def _create_user_and_data(tag: str):
            email = f"cleanup_{tag}_{uuid.uuid4().hex[:8]}@croppulse.ai"
            pw = "SecurePass123!"
            reg = client.post(
                "/api/v1/auth/register",
                json={"name": f"Farmer {tag}", "email": email, "password": pw, "role": "farmer"},
            )
            assert reg.status_code == 201, reg.text
            login = client.post("/api/v1/auth/login", json={"email": email, "password": pw})
            assert login.status_code == 200, login.text
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            me = client.get("/api/v1/auth/me", headers=headers)
            assert me.status_code == 200, me.text
            user_id = me.json()["uid"]

            risk_res = client.post(
                "/api/v1/risk/predict",
                json={"temperature": 28.0, "humidity": 84.0, "rainfall": 6.0, "month": 7, "crop_type": "Grapevine"},
                headers=headers,
            )
            assert risk_res.status_code == 200, risk_res.text

            img = Image.new("RGB", (224, 224), color=(45, 130, 50))
            buf = io.BytesIO()
            img.save(buf, format="JPEG")
            buf.seek(0)
            det_res = client.post(
                "/api/v1/disease/detect",
                files={"file": ("leaf.jpg", buf, "image/jpeg")},
                data={"crop_type": "Tomato"},
                headers=headers,
            )
            assert det_res.status_code == 201, det_res.text

            chat_res = client.post(
                "/api/v1/assistant/chat",
                json={"query": "How do I protect tomato leaves?", "diagnosis_id": det_res.json()["prediction_id"]},
                headers=headers,
            )
            assert chat_res.status_code == 200, chat_res.text

            return user_id, headers, det_res.json(), risk_res.json(), chat_res.json()["session_id"]

        user_a_id, headers_a, det_a, risk_a, _ = _create_user_and_data("a")
        _, headers_b, _, _, sess_b = _create_user_and_data("b")

        # Insert an expired refresh token and an orphaned StoredFileORM blob
        expired_tok = f"expired_tok_{uuid.uuid4().hex[:16]}"
        orphan_file_id = f"orphan_{uuid.uuid4().hex[:12]}"
        with db_manager.session_scope() as db:
            db.add(
                RefreshTokenORM(
                    token=expired_tok,
                    user_id=user_a_id,
                    expires_at=datetime.now(timezone.utc) - timedelta(days=2),
                )
            )
            db.add(
                StoredFileORM(
                    file_id=orphan_file_id,
                    filename="orphan.jpg",
                    content_type="image/jpeg",
                    size_bytes=12,
                    content=b"orphan-bytes",
                )
            )

        # 1. Single risk item delete + 404 on retry
        del_risk = client.delete(f"/api/v1/history/risk/{risk_a['assessment_id']}", headers=headers_a)
        assert del_risk.status_code == 200, del_risk.text
        del_risk_again = client.delete(f"/api/v1/history/risk/{risk_a['assessment_id']}", headers=headers_a)
        assert del_risk_again.status_code == 404

        # 2. Single disease item delete -> stored image returns 404
        del_det = client.delete(f"/api/v1/history/disease/{det_a['prediction_id']}", headers=headers_a)
        assert del_det.status_code == 200, del_det.text
        assert client.get(det_a["image_url"]).status_code == 404

        # 3. Re-add one risk + one disease for user A, then clear all history
        re_risk = client.post(
            "/api/v1/risk/predict",
            json={"temperature": 27.0, "humidity": 78.0, "rainfall": 2.0, "month": 8, "crop_type": "Grapevine"},
            headers=headers_a,
        )
        assert re_risk.status_code == 200, re_risk.text
        img2 = Image.new("RGB", (224, 224), color=(50, 140, 60))
        buf2 = io.BytesIO()
        img2.save(buf2, format="JPEG")
        buf2.seek(0)
        det_a2 = client.post(
            "/api/v1/disease/detect",
            files={"file": ("leaf2.jpg", buf2, "image/jpeg")},
            data={"crop_type": "Tomato"},
            headers=headers_a,
        )
        assert det_a2.status_code == 201

        clear_res = client.delete("/api/v1/history?scope=all", headers=headers_a)
        assert clear_res.status_code == 200, clear_res.text
        payload = clear_res.json()
        assert payload["success"] is True
        assert payload["deleted_disease_count"] >= 1
        assert payload["deleted_risk_count"] >= 1
        assert payload["deleted_chat_sessions_count"] >= 1
        assert payload["purged_expired_tokens_count"] >= 1
        assert payload["deleted_files_count"] >= 1

        # User A history is empty & total_predictions reset to 0
        assert client.get("/api/v1/history", headers=headers_a).json()["total"] == 0
        assert client.get("/api/v1/history/risk", headers=headers_a).json()["total"] == 0
        assert client.get("/api/v1/assistant/sessions", headers=headers_a).json()["sessions"] == []

        with db_manager.session() as db:
            user_a_row = db.get(UserORM, user_a_id)
            assert user_a_row.total_predictions == 0
            assert db.get(RefreshTokenORM, expired_tok) is None
            assert db.get(StoredFileORM, orphan_file_id) is None

        # User B's data remains untouched
        assert client.get("/api/v1/history", headers=headers_b).json()["total"] == 1
        assert client.get("/api/v1/history/risk", headers=headers_b).json()["total"] == 1
        b_sessions = client.get("/api/v1/assistant/sessions", headers=headers_b).json()["sessions"]
        assert any(s["session_id"] == sess_b for s in b_sessions)

        # Clean up user B history as well so test DB stays tidy
        assert client.delete("/api/v1/history?scope=all", headers=headers_b).status_code == 200
