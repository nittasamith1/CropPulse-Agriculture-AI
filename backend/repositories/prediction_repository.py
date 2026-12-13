"""
CropPulse – PostgreSQL Prediction & Risk Repository
SQLAlchemy 2.0 data access for plant disease predictions, risk assessments,
analytics aggregations, and farmer dashboard history off the event loop.
"""

import calendar
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import delete, func, select, text, update

from backend.db.models import (
    ChatMessageORM,
    ChatSessionORM,
    DiseasePredictionORM,
    RefreshTokenORM,
    ResetTokenORM,
    RiskAssessmentORM,
    StoredFileORM,
    UserORM,
)
from backend.db.session import db_manager, run_db


def _extract_file_id(image_url: Optional[str]) -> Optional[str]:
    if not image_url:
        return None
    marker = "/api/v1/files/"
    if marker in image_url:
        return image_url.split(marker, 1)[1].split("?", 1)[0].strip() or None
    return None


def _pred_to_dict(row: Optional[DiseasePredictionORM]) -> Optional[Dict[str, Any]]:
    if row is None:
        return None
    return {
        "prediction_id": row.prediction_id,
        "user_id": row.user_id,
        "farm_id": row.farm_id,
        "image_url": row.image_url,
        "disease_name": row.disease_name,
        "disease_class_key": row.disease_class_key,
        "confidence": row.confidence,
        "confidence_margin": row.confidence_margin,
        "normalized_entropy": row.normalized_entropy,
        "prediction_status": row.prediction_status,
        "severity": row.severity,
        "is_healthy": row.is_healthy,
        "crop_type": row.crop_type,
        "is_supported_crop": row.is_supported_crop,
        "crop_mismatch": row.crop_mismatch,
        "crop_warning": row.crop_warning,
        "quality_warning": row.quality_warning,
        "image_quality": row.image_quality,
        "uncertainty_reason": row.uncertainty_reason,
        "treatments": list(row.treatments or []),
        "prevention_tips": list(row.prevention_tips or []),
        "recommended_pesticides": list(row.recommended_pesticides or []),
        "organic_remedies": list(row.organic_remedies or []),
        "organic_alternatives": list(row.organic_remedies or []),
        "top_3": list(row.top_3 or []),
        "explanation_available": row.explanation_available,
        "explanation_data_uri": row.explanation_data_uri,
        "notes": row.notes,
        "model_architecture": row.model_architecture,
        "model_version": row.model_version,
        "created_at": row.created_at,
    }


def _risk_to_dict(row: Optional[RiskAssessmentORM]) -> Optional[Dict[str, Any]]:
    if row is None:
        return None
    return {
        "assessment_id": row.assessment_id,
        "user_id": row.user_id,
        "crop_type": row.crop_type,
        "is_supported_crop": row.is_supported_crop,
        "temperature": row.temperature,
        "humidity": row.humidity,
        "rainfall": row.rainfall,
        "month": row.month,
        "risk_level": row.risk_level,
        "risk_score": row.risk_score,
        "disease_probability": row.disease_probability,
        "probabilities": dict(row.probabilities or {}),
        "contributing_factors": list(row.contributing_factors or []),
        "crop_scope_warning": row.crop_scope_warning,
        "model_algorithm": row.model_algorithm,
        "model_version": row.model_version,
        "created_at": row.created_at,
    }


def _save_disease_sync(data: Dict[str, Any]) -> Dict[str, Any]:
    with db_manager.session_scope() as sess:
        row = DiseasePredictionORM(
            prediction_id=data["prediction_id"],
            user_id=data["user_id"],
            farm_id=data.get("farm_id"),
            image_url=data["image_url"],
            disease_name=data["disease_name"],
            disease_class_key=data.get("disease_class_key"),
            confidence=float(data["confidence"]),
            confidence_margin=data.get("confidence_margin"),
            normalized_entropy=data.get("normalized_entropy"),
            prediction_status=data.get("prediction_status", "CONFIDENT"),
            severity=data["severity"],
            is_healthy=bool(data.get("is_healthy", False)),
            crop_type=data.get("crop_type"),
            is_supported_crop=bool(data.get("is_supported_crop", True)),
            crop_mismatch=bool(data.get("crop_mismatch", False)),
            crop_warning=data.get("crop_warning"),
            quality_warning=data.get("quality_warning"),
            image_quality=data.get("image_quality"),
            uncertainty_reason=data.get("uncertainty_reason"),
            treatments=list(data.get("treatments", [])),
            prevention_tips=list(data.get("prevention_tips", [])),
            recommended_pesticides=list(data.get("recommended_pesticides", [])),
            organic_remedies=list(data.get("organic_remedies", [])),
            top_3=list(data.get("top_3", [])),
            explanation_available=bool(data.get("explanation_available", False)),
            explanation_data_uri=data.get("explanation_data_uri"),
            notes=data.get("notes"),
            model_architecture=data.get("model_architecture"),
            model_version=data.get("model_version", "EfficientNet-B0"),
            created_at=data.get("created_at") or datetime.now(timezone.utc),
        )
        sess.merge(row)
        user = sess.get(UserORM, data["user_id"])
        if user is not None:
            user.total_predictions = int(user.total_predictions or 0) + 1
        sess.flush()
        return data


def _get_disease_sync(prediction_id: str) -> Optional[Dict[str, Any]]:
    with db_manager.session() as sess:
        return _pred_to_dict(sess.get(DiseasePredictionORM, prediction_id))


def _list_disease_sync(
    user_id: Optional[str],
    farm_id: Optional[str],
    severity: Optional[str],
    page: int,
    page_size: int,
) -> Tuple[List[Dict[str, Any]], int]:
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    offset = (page - 1) * page_size
    with db_manager.session() as sess:
        conditions = []
        if user_id:
            conditions.append(DiseasePredictionORM.user_id == user_id)
        if farm_id:
            conditions.append(DiseasePredictionORM.farm_id == farm_id)
        if severity:
            conditions.append(DiseasePredictionORM.severity == severity)
        total = int(
            sess.execute(select(func.count()).select_from(DiseasePredictionORM).where(*conditions)).scalar()
            or 0
        )
        rows = (
            sess.execute(
                select(DiseasePredictionORM)
                .where(*conditions)
                .order_by(DiseasePredictionORM.created_at.desc())
                .offset(offset)
                .limit(page_size)
            )
            .scalars()
            .all()
        )
        return [_pred_to_dict(r) for r in rows], total


def _analytics_summary_sync(user_id: Optional[str]) -> Dict[str, Any]:
    with db_manager.session() as sess:
        conditions = [DiseasePredictionORM.user_id == user_id] if user_id else []
        total = int(
            sess.execute(select(func.count()).select_from(DiseasePredictionORM).where(*conditions)).scalar()
            or 0
        )
        top_rows = sess.execute(
            select(DiseasePredictionORM.disease_name, func.count().label("cnt"))
            .where(*conditions)
            .group_by(DiseasePredictionORM.disease_name)
            .order_by(func.count().desc())
            .limit(6)
        ).all()
        return {
            "total_disease_predictions": total,
            "total_predictions": total,
            "top_diseases": [{"disease": name, "count": int(cnt)} for name, cnt in top_rows if name],
        }


def _severity_breakdown_sync(user_id: Optional[str]) -> Dict[str, int]:
    breakdown = {"healthy": 0, "mild": 0, "moderate": 0, "severe": 0, "uncertain": 0}
    with db_manager.session() as sess:
        conditions = [DiseasePredictionORM.user_id == user_id] if user_id else []
        for sev, cnt in sess.execute(
            select(DiseasePredictionORM.severity, func.count().label("cnt"))
            .where(*conditions)
            .group_by(DiseasePredictionORM.severity)
        ).all():
            key = (sev or "").lower()
            if key:
                breakdown[key] = int(cnt)
    return breakdown


def _health_counts_sync(user_id: Optional[str]) -> Dict[str, int]:
    with db_manager.session() as sess:
        conditions = [DiseasePredictionORM.user_id == user_id] if user_id else []
        healthy = int(
            sess.execute(
                select(func.count())
                .select_from(DiseasePredictionORM)
                .where(*conditions, DiseasePredictionORM.is_healthy.is_(True))
            ).scalar()
            or 0
        )
        diseased = int(
            sess.execute(
                select(func.count())
                .select_from(DiseasePredictionORM)
                .where(*conditions, DiseasePredictionORM.is_healthy.is_(False))
            ).scalar()
            or 0
        )
        return {"healthy_count": healthy, "diseased_count": diseased}


def _monthly_counts_sync(user_id: Optional[str], months: int) -> Dict[str, int]:
    now = datetime.now(timezone.utc)
    month_keys = []
    cur_year, cur_month = now.year, now.month
    for _ in range(months):
        month_keys.append((cur_year, cur_month, f"{calendar.month_abbr[cur_month]} {cur_year}"))
        cur_month -= 1
        if cur_month < 1:
            cur_month = 12
            cur_year -= 1

    disease_counts = {label: 0 for _, _, label in month_keys}
    oldest_year, oldest_month, _ = month_keys[-1]
    start_date = datetime(oldest_year, oldest_month, 1, tzinfo=timezone.utc)

    with db_manager.session() as sess:
        conditions = [DiseasePredictionORM.created_at >= start_date]
        if user_id:
            conditions.append(DiseasePredictionORM.user_id == user_id)
        dates = sess.execute(select(DiseasePredictionORM.created_at).where(*conditions)).scalars().all()
        counter: Counter = Counter()
        for dt in dates:
            if dt is not None:
                counter[f"{calendar.month_abbr[dt.month]} {dt.year}"] += 1
        for lbl in disease_counts:
            if lbl in counter:
                disease_counts[lbl] = counter[lbl]
    return disease_counts


def _save_risk_sync(data: Dict[str, Any]) -> Dict[str, Any]:
    with db_manager.session_scope() as sess:
        uid = data.get("user_id")
        if uid and sess.get(UserORM, uid) is None:
            uid = None
        row = RiskAssessmentORM(
            assessment_id=data["assessment_id"],
            user_id=uid,
            crop_type=data.get("crop_type", "Grapevine"),
            is_supported_crop=bool(data.get("is_supported_crop", True)),
            temperature=float(data["temperature"]),
            humidity=float(data["humidity"]),
            rainfall=float(data.get("rainfall", 0.0)),
            month=int(data.get("month", 6)),
            risk_level=data["risk_level"],
            risk_score=int(data["risk_score"]),
            disease_probability=float(data["disease_probability"]),
            probabilities=dict(data.get("probabilities", {})),
            contributing_factors=list(data.get("contributing_factors", [])),
            crop_scope_warning=data.get("crop_scope_warning"),
            model_algorithm=data.get("model_algorithm", "Random Forest"),
            model_version=data.get("model_version", "1.0.0"),
            created_at=data.get("created_at") or datetime.now(timezone.utc),
        )
        sess.merge(row)
    return data


def _list_risk_sync(
    user_id: Optional[str], page: int, page_size: int
) -> Tuple[List[Dict[str, Any]], int]:
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    offset = (page - 1) * page_size
    with db_manager.session() as sess:
        conditions = [RiskAssessmentORM.user_id == user_id] if user_id else []
        total = int(
            sess.execute(select(func.count()).select_from(RiskAssessmentORM).where(*conditions)).scalar()
            or 0
        )
        rows = (
            sess.execute(
                select(RiskAssessmentORM)
                .where(*conditions)
                .order_by(RiskAssessmentORM.created_at.desc())
                .offset(offset)
                .limit(page_size)
            )
            .scalars()
            .all()
        )
        return [_risk_to_dict(r) for r in rows], total


def _delete_disease_sync(prediction_id: str, user_id: str) -> Tuple[bool, Optional[str]]:
    with db_manager.session_scope() as sess:
        row = sess.get(DiseasePredictionORM, prediction_id)
        if row is None or row.user_id != user_id:
            return False, None
        file_id = _extract_file_id(row.image_url)
        sess.execute(
            update(ChatSessionORM)
            .where(ChatSessionORM.linked_prediction_id == prediction_id)
            .values(linked_prediction_id=None)
        )
        sess.delete(row)
        sess.flush()

        remaining = int(
            sess.execute(
                select(func.count())
                .select_from(DiseasePredictionORM)
                .where(DiseasePredictionORM.user_id == user_id)
            ).scalar()
            or 0
        )
        user = sess.get(UserORM, user_id)
        if user is not None:
            user.total_predictions = remaining

        if file_id:
            other_refs = int(
                sess.execute(
                    select(func.count())
                    .select_from(DiseasePredictionORM)
                    .where(DiseasePredictionORM.image_url.contains(file_id))
                ).scalar()
                or 0
            )
            if other_refs == 0:
                sess.execute(delete(StoredFileORM).where(StoredFileORM.file_id == file_id))
            else:
                file_id = None

        return True, file_id


def _delete_risk_sync(assessment_id: str, user_id: str) -> bool:
    with db_manager.session_scope() as sess:
        row = sess.get(RiskAssessmentORM, assessment_id)
        if row is None or row.user_id != user_id:
            return False
        sess.delete(row)
        return True


def _clear_history_sync(user_id: str, scope: str = "all") -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    deleted_disease = 0
    deleted_risk = 0
    deleted_chats = 0
    deleted_db_files = 0
    file_ids_to_clean: List[str] = []

    with db_manager.session_scope() as sess:
        if scope in ("disease", "all"):
            urls = (
                sess.execute(
                    select(DiseasePredictionORM.image_url).where(
                        DiseasePredictionORM.user_id == user_id
                    )
                )
                .scalars()
                .all()
            )
            for url in urls:
                fid = _extract_file_id(url)
                if fid:
                    file_ids_to_clean.append(fid)

            sess.execute(
                update(ChatSessionORM)
                .where(ChatSessionORM.user_id == user_id)
                .values(linked_prediction_id=None)
            )
            res_d = sess.execute(
                delete(DiseasePredictionORM).where(DiseasePredictionORM.user_id == user_id)
            )
            deleted_disease = int(res_d.rowcount or 0)

            user = sess.get(UserORM, user_id)
            if user is not None:
                user.total_predictions = 0

            if file_ids_to_clean:
                referenced = set(
                    _extract_file_id(u)
                    for u in sess.execute(select(DiseasePredictionORM.image_url)).scalars().all()
                )
                to_drop = [fid for fid in set(file_ids_to_clean) if fid not in referenced]
                file_ids_to_clean = to_drop
                if to_drop:
                    res_f = sess.execute(
                        delete(StoredFileORM).where(StoredFileORM.file_id.in_(to_drop))
                    )
                    deleted_db_files += int(res_f.rowcount or 0)

        if scope in ("risk", "all"):
            res_r = sess.execute(
                delete(RiskAssessmentORM).where(RiskAssessmentORM.user_id == user_id)
            )
            deleted_risk = int(res_r.rowcount or 0)

        if scope in ("chat", "all"):
            session_ids = (
                sess.execute(
                    select(ChatSessionORM.session_id).where(ChatSessionORM.user_id == user_id)
                )
                .scalars()
                .all()
            )
            if session_ids:
                sess.execute(
                    delete(ChatMessageORM).where(ChatMessageORM.session_id.in_(session_ids))
                )
                res_c = sess.execute(
                    delete(ChatSessionORM).where(ChatSessionORM.user_id == user_id)
                )
                deleted_chats = int(res_c.rowcount or 0)

        # Database hygiene: purge expired auth tokens + any orphaned binary file blobs
        purged_refresh = sess.execute(
            delete(RefreshTokenORM).where(RefreshTokenORM.expires_at < now)
        ).rowcount or 0
        purged_reset = sess.execute(
            delete(ResetTokenORM).where(ResetTokenORM.expires_at < now)
        ).rowcount or 0

        all_referenced_fids = {
            fid
            for fid in (
                _extract_file_id(u)
                for u in sess.execute(select(DiseasePredictionORM.image_url)).scalars().all()
            )
            if fid
        }
        stored_fids = sess.execute(select(StoredFileORM.file_id)).scalars().all()
        orphan_fids = [fid for fid in stored_fids if fid not in all_referenced_fids]
        purged_orphans = 0
        if orphan_fids:
            purged_orphans = int(
                sess.execute(
                    delete(StoredFileORM).where(StoredFileORM.file_id.in_(orphan_fids))
                ).rowcount
                or 0
            )
            file_ids_to_clean.extend(orphan_fids)

    # Refresh PostgreSQL query planner statistics after bulk cleanup
    analyzed = False
    if "PostgreSQL" in db_manager.engine_label:
        try:
            with db_manager.session_scope() as sess:
                sess.execute(text("ANALYZE disease_predictions"))
                sess.execute(text("ANALYZE risk_assessments"))
                sess.execute(text("ANALYZE stored_files"))
                analyzed = True
        except Exception:
            pass

    return {
        "scope": scope,
        "deleted_disease_count": deleted_disease,
        "deleted_risk_count": deleted_risk,
        "deleted_chat_sessions_count": deleted_chats,
        "deleted_files_count": deleted_db_files + purged_orphans,
        "purged_expired_tokens_count": int(purged_refresh) + int(purged_reset),
        "database_analyzed": analyzed,
        "file_ids_to_clean_disk": sorted(set(file_ids_to_clean)),
    }


class PredictionRepository:
    """Non-blocking SQLAlchemy repository for disease & environmental risk records."""

    async def save_disease_prediction(self, data: Dict[str, Any]) -> Dict[str, Any]:
        return await run_db(_save_disease_sync, data)

    async def get_disease_prediction(self, prediction_id: str) -> Optional[Dict[str, Any]]:
        return await run_db(_get_disease_sync, prediction_id)

    async def get_prediction_by_id(
        self, prediction_id: str, user_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        pred = await self.get_disease_prediction(prediction_id)
        if pred and user_id and pred.get("user_id") != user_id:
            return None
        return pred

    async def list_disease_predictions_paginated(
        self,
        user_id: Optional[str] = None,
        farm_id: Optional[str] = None,
        severity: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[Dict[str, Any]], int]:
        return await run_db(_list_disease_sync, user_id, farm_id, severity, page, page_size)

    async def get_analytics_summary(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        return await run_db(_analytics_summary_sync, user_id)

    async def get_severity_breakdown(self, user_id: Optional[str] = None) -> Dict[str, int]:
        return await run_db(_severity_breakdown_sync, user_id)

    async def get_health_counts(self, user_id: Optional[str] = None) -> Dict[str, int]:
        return await run_db(_health_counts_sync, user_id)

    async def get_monthly_counts(
        self, user_id: Optional[str] = None, months: int = 6
    ) -> Dict[str, int]:
        return await run_db(_monthly_counts_sync, user_id, months)

    async def save_risk_assessment(self, data: Dict[str, Any]) -> Dict[str, Any]:
        return await run_db(_save_risk_sync, data)

    async def list_risk_assessments(
        self, user_id: Optional[str] = None, page: int = 1, page_size: int = 20
    ) -> Tuple[List[Dict[str, Any]], int]:
        return await run_db(_list_risk_sync, user_id, page, page_size)

    async def delete_disease_prediction(
        self, prediction_id: str, user_id: str
    ) -> Tuple[bool, Optional[str]]:
        return await run_db(_delete_disease_sync, prediction_id, user_id)

    async def delete_risk_assessment(self, assessment_id: str, user_id: str) -> bool:
        return await run_db(_delete_risk_sync, assessment_id, user_id)

    async def clear_user_history(
        self, user_id: str, scope: str = "all"
    ) -> Dict[str, Any]:
        return await run_db(_clear_history_sync, user_id, scope)


prediction_repository = PredictionRepository()
