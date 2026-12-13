"""
CropPulse – SQLAlchemy 2.0 ORM Models for PostgreSQL
Defines relational tables for users, auth tokens, disease predictions,
environmental risk assessments, and AI assistant chat sessions/messages.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from backend.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserORM(Base):
    __tablename__ = "users"

    uid = Column(String(64), primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    name = Column(String(120), nullable=False)
    role = Column(String(32), nullable=False, default="farmer")
    phone = Column(String(32), nullable=True)
    state = Column(String(120), nullable=True)
    district = Column(String(120), nullable=True)
    profile_picture_url = Column(String(512), nullable=True)
    farm_ids = Column(JSON, nullable=False, default=list)
    is_email_verified = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    total_predictions = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    predictions = relationship("DiseasePredictionORM", back_populates="user", cascade="all, delete-orphan")
    risk_assessments = relationship("RiskAssessmentORM", back_populates="user", cascade="all, delete-orphan")
    chat_sessions = relationship("ChatSessionORM", back_populates="user", cascade="all, delete-orphan")


class RefreshTokenORM(Base):
    __tablename__ = "refresh_tokens"

    token = Column(String(512), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.uid", ondelete="CASCADE"), nullable=False, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class ResetTokenORM(Base):
    __tablename__ = "reset_tokens"

    token = Column(String(128), primary_key=True)
    email = Column(String(255), nullable=False, index=True)
    type = Column(String(32), nullable=False, default="reset_password")
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class StoredFileORM(Base):
    """Persistent binary blob store so uploaded leaf photos survive ephemeral container restarts."""

    __tablename__ = "stored_files"

    file_id = Column(String(128), primary_key=True)
    filename = Column(String(255), nullable=False)
    content_type = Column(String(128), nullable=False, default="application/octet-stream")
    size_bytes = Column(Integer, nullable=False, default=0)
    content = Column(LargeBinary, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class DiseasePredictionORM(Base):
    __tablename__ = "disease_predictions"
    __table_args__ = (
        Index("ix_disease_user_created", "user_id", "created_at"),
    )

    prediction_id = Column(String(64), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.uid", ondelete="CASCADE"), nullable=False, index=True)
    farm_id = Column(String(64), nullable=True, index=True)
    image_url = Column(String(512), nullable=False)
    disease_name = Column(String(255), nullable=False)
    disease_class_key = Column(String(255), nullable=True)
    confidence = Column(Float, nullable=False)
    confidence_margin = Column(Float, nullable=True)
    normalized_entropy = Column(Float, nullable=True)
    prediction_status = Column(String(32), nullable=False, default="CONFIDENT")
    severity = Column(String(32), nullable=False, index=True)
    is_healthy = Column(Boolean, nullable=False, default=False)
    crop_type = Column(String(80), nullable=True)
    is_supported_crop = Column(Boolean, nullable=False, default=True)
    crop_mismatch = Column(Boolean, nullable=False, default=False)
    crop_warning = Column(Text, nullable=True)
    quality_warning = Column(Text, nullable=True)
    image_quality = Column(JSON, nullable=True)
    uncertainty_reason = Column(Text, nullable=True)
    treatments = Column(JSON, nullable=False, default=list)
    prevention_tips = Column(JSON, nullable=False, default=list)
    recommended_pesticides = Column(JSON, nullable=False, default=list)
    organic_remedies = Column(JSON, nullable=False, default=list)
    top_3 = Column(JSON, nullable=False, default=list)
    explanation_available = Column(Boolean, nullable=False, default=False)
    explanation_data_uri = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    model_architecture = Column(String(64), nullable=True)
    model_version = Column(String(128), nullable=False, default="EfficientNet-B0")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)

    user = relationship("UserORM", back_populates="predictions")


class RiskAssessmentORM(Base):
    __tablename__ = "risk_assessments"
    __table_args__ = (
        Index("ix_risk_user_created", "user_id", "created_at"),
    )

    assessment_id = Column(String(64), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.uid", ondelete="SET NULL"), nullable=True, index=True)
    crop_type = Column(String(80), nullable=False, default="Grapevine")
    is_supported_crop = Column(Boolean, nullable=False, default=True)
    temperature = Column(Float, nullable=False)
    humidity = Column(Float, nullable=False)
    rainfall = Column(Float, nullable=False, default=0.0)
    month = Column(Integer, nullable=False, default=6)
    risk_level = Column(String(32), nullable=False)
    risk_score = Column(Integer, nullable=False)
    disease_probability = Column(Float, nullable=False)
    probabilities = Column(JSON, nullable=False, default=dict)
    contributing_factors = Column(JSON, nullable=False, default=list)
    crop_scope_warning = Column(Text, nullable=True)
    model_algorithm = Column(String(64), nullable=False)
    model_version = Column(String(32), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)

    user = relationship("UserORM", back_populates="risk_assessments")


class ChatSessionORM(Base):
    __tablename__ = "chat_sessions"
    __table_args__ = (
        Index("ix_chat_user_updated", "user_id", "updated_at"),
    )

    session_id = Column(String(64), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.uid", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False, default="Crop Health Consultation")
    linked_prediction_id = Column(
        String(64), ForeignKey("disease_predictions.prediction_id", ondelete="SET NULL"), nullable=True
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    user = relationship("UserORM", back_populates="chat_sessions")
    messages = relationship(
        "ChatMessageORM",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ChatMessageORM.created_at",
    )


class ChatMessageORM(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), ForeignKey("chat_sessions.session_id", ondelete="CASCADE"), nullable=False, index=True)
    sender = Column(String(24), nullable=False)  # "user" | "assistant"
    message_text = Column(Text, nullable=False)
    detected_intent = Column(String(64), nullable=True)
    citations = Column(JSON, nullable=False, default=list)
    llm_used = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)

    session = relationship("ChatSessionORM", back_populates="messages")
