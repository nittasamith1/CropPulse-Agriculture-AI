"""Initial CropPulse PostgreSQL + pgvector schema

Revision ID: 001_initial_croppulse
Revises:
Create Date: 2026-12-12
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

revision: str = "001_initial_croppulse"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    existing = set(sa.inspect(bind).get_table_names())

    if "users" not in existing:
        op.create_table(
            "users",
            sa.Column("uid", sa.String(length=64), primary_key=True),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("hashed_password", sa.String(length=255), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("role", sa.String(length=32), nullable=False, server_default="farmer"),
            sa.Column("phone", sa.String(length=32), nullable=True),
            sa.Column("state", sa.String(length=120), nullable=True),
            sa.Column("district", sa.String(length=120), nullable=True),
            sa.Column("profile_picture_url", sa.String(length=512), nullable=True),
            sa.Column("farm_ids", sa.JSON(), nullable=False),
            sa.Column("is_email_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("total_predictions", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_users_email", "users", ["email"], unique=True)

    if "refresh_tokens" not in existing:
        op.create_table(
            "refresh_tokens",
            sa.Column("token", sa.String(length=512), primary_key=True),
            sa.Column("user_id", sa.String(length=64), sa.ForeignKey("users.uid", ondelete="CASCADE"), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])

    if "reset_tokens" not in existing:
        op.create_table(
            "reset_tokens",
            sa.Column("token", sa.String(length=128), primary_key=True),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("type", sa.String(length=32), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_reset_tokens_email", "reset_tokens", ["email"])

    if "disease_predictions" not in existing:
        op.create_table(
            "disease_predictions",
            sa.Column("prediction_id", sa.String(length=64), primary_key=True),
            sa.Column("user_id", sa.String(length=64), sa.ForeignKey("users.uid", ondelete="CASCADE"), nullable=False),
            sa.Column("farm_id", sa.String(length=64), nullable=True),
            sa.Column("image_url", sa.String(length=512), nullable=False),
            sa.Column("disease_name", sa.String(length=255), nullable=False),
            sa.Column("disease_class_key", sa.String(length=255), nullable=True),
            sa.Column("confidence", sa.Float(), nullable=False),
            sa.Column("confidence_margin", sa.Float(), nullable=True),
            sa.Column("normalized_entropy", sa.Float(), nullable=True),
            sa.Column("prediction_status", sa.String(length=32), nullable=False, server_default="CONFIDENT"),
            sa.Column("severity", sa.String(length=32), nullable=False),
            sa.Column("is_healthy", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("crop_type", sa.String(length=80), nullable=True),
            sa.Column("is_supported_crop", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("crop_mismatch", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("crop_warning", sa.Text(), nullable=True),
            sa.Column("quality_warning", sa.Text(), nullable=True),
            sa.Column("image_quality", sa.JSON(), nullable=True),
            sa.Column("uncertainty_reason", sa.Text(), nullable=True),
            sa.Column("treatments", sa.JSON(), nullable=False),
            sa.Column("prevention_tips", sa.JSON(), nullable=False),
            sa.Column("recommended_pesticides", sa.JSON(), nullable=False),
            sa.Column("organic_remedies", sa.JSON(), nullable=False),
            sa.Column("top_3", sa.JSON(), nullable=False),
            sa.Column("explanation_available", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("explanation_data_uri", sa.Text(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("model_architecture", sa.String(length=64), nullable=True),
            sa.Column("model_version", sa.String(length=128), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_disease_predictions_user_id", "disease_predictions", ["user_id"])
        op.create_index("ix_disease_predictions_created_at", "disease_predictions", ["created_at"])

    if "risk_assessments" not in existing:
        op.create_table(
            "risk_assessments",
            sa.Column("assessment_id", sa.String(length=64), primary_key=True),
            sa.Column("user_id", sa.String(length=64), sa.ForeignKey("users.uid", ondelete="SET NULL"), nullable=True),
            sa.Column("crop_type", sa.String(length=80), nullable=False),
            sa.Column("is_supported_crop", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("temperature", sa.Float(), nullable=False),
            sa.Column("humidity", sa.Float(), nullable=False),
            sa.Column("rainfall", sa.Float(), nullable=False),
            sa.Column("month", sa.Integer(), nullable=False),
            sa.Column("risk_level", sa.String(length=32), nullable=False),
            sa.Column("risk_score", sa.Integer(), nullable=False),
            sa.Column("disease_probability", sa.Float(), nullable=False),
            sa.Column("probabilities", sa.JSON(), nullable=False),
            sa.Column("contributing_factors", sa.JSON(), nullable=False),
            sa.Column("crop_scope_warning", sa.Text(), nullable=True),
            sa.Column("model_algorithm", sa.String(length=64), nullable=False),
            sa.Column("model_version", sa.String(length=32), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_risk_assessments_user_id", "risk_assessments", ["user_id"])
        op.create_index("ix_risk_assessments_created_at", "risk_assessments", ["created_at"])

    if "chat_sessions" not in existing:
        op.create_table(
            "chat_sessions",
            sa.Column("session_id", sa.String(length=64), primary_key=True),
            sa.Column("user_id", sa.String(length=64), sa.ForeignKey("users.uid", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column(
                "linked_prediction_id",
                sa.String(length=64),
                sa.ForeignKey("disease_predictions.prediction_id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_chat_sessions_user_id", "chat_sessions", ["user_id"])

    if "chat_messages" not in existing:
        op.create_table(
            "chat_messages",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "session_id",
                sa.String(length=64),
                sa.ForeignKey("chat_sessions.session_id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("sender", sa.String(length=24), nullable=False),
            sa.Column("message_text", sa.Text(), nullable=False),
            sa.Column("detected_intent", sa.String(length=64), nullable=True),
            sa.Column("citations", sa.JSON(), nullable=False),
            sa.Column("llm_used", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_chat_messages_session_id", "chat_messages", ["session_id"])

    if bind.dialect.name == "postgresql" and "knowledge_chunks" not in existing:
        op.create_table(
            "knowledge_chunks",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("chunk_hash", sa.String(length=64), nullable=False),
            sa.Column("source_filename", sa.String(length=255), nullable=False),
            sa.Column("source_title", sa.String(length=512), nullable=False),
            sa.Column("institution", sa.String(length=512), nullable=False),
            sa.Column("crops_json", sa.Text(), nullable=False),
            sa.Column("urls_json", sa.Text(), nullable=False),
            sa.Column("page_number", sa.Integer(), nullable=True),
            sa.Column("chunk_index", sa.Integer(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("embedding", Vector(384), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_knowledge_chunks_chunk_hash", "knowledge_chunks", ["chunk_hash"], unique=True)
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_knowledge_chunks_embedding_hnsw "
            "ON knowledge_chunks USING hnsw (embedding vector_cosine_ops)"
        )


def downgrade() -> None:
    op.drop_table("chat_messages")
    op.drop_table("chat_sessions")
    op.drop_table("risk_assessments")
    op.drop_table("disease_predictions")
    op.drop_table("reset_tokens")
    op.drop_table("refresh_tokens")
    op.drop_table("users")
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.drop_table("knowledge_chunks")
