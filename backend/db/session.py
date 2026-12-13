"""
CropPulse – SQLAlchemy Declarative Base & Engine/Session Management
Follows Neon Postgres best practices:
- Pooled connection string (DATABASE_URL) for runtime application traffic
- Direct unpooled connection string (DATABASE_URL_UNPOOLED) for DDL & migrations
- pool_pre_ping=True and pool_recycle=300 to handle Neon scale-to-zero smoothly
- Isolated in-memory/file SQLite fallback exclusively when APP_ENV == "testing"
"""

import asyncio
import os
from contextlib import contextmanager
from typing import Callable, Generator, Optional, TypeVar

_T = TypeVar("_T")


async def run_db(fn: Callable[..., _T], *args, **kwargs) -> _T:
    """Run blocking SQLAlchemy I/O in a worker thread so FastAPI's event loop stays responsive."""
    return await asyncio.to_thread(fn, *args, **kwargs)

from loguru import logger
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from backend.config import settings


class Base(DeclarativeBase):
    """Shared declarative base for CropPulse transactional Postgres models."""
    pass


class DatabaseManager:
    """Manages pooled runtime engine and direct DDL engine."""

    def __init__(self):
        self._runtime_engine: Optional[Engine] = None
        self._direct_engine: Optional[Engine] = None
        self._session_factory: Optional[sessionmaker] = None
        self.engine_label: str = "PostgreSQL (Neon)"

    def _build_engines(self) -> None:
        if self._runtime_engine is not None:
            return

        if settings.APP_ENV == "testing" and "DATABASE_URL" not in os.environ:
            # Isolated SQLite test DB so pytest never touches live Neon production data unless explicitly requested
            self._runtime_engine = create_engine(
                "sqlite://",
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
            )
            self._direct_engine = self._runtime_engine
            self.engine_label = "SQLite (testing)"
        else:
            runtime_url = settings.postgres_url
            direct_url = settings.postgres_unpooled_url
            if runtime_url.startswith("sqlite"):
                self._runtime_engine = create_engine(
                    runtime_url,
                    connect_args={"check_same_thread": False},
                    poolclass=StaticPool,
                )
                self._direct_engine = self._runtime_engine
                self.engine_label = "SQLite"
            else:
                self._runtime_engine = create_engine(
                    runtime_url,
                    pool_pre_ping=True,
                    pool_recycle=300,
                    pool_size=5,
                    max_overflow=10,
                    connect_args={
                        "connect_timeout": 10,
                        "keepalives": 1,
                        "keepalives_idle": 30,
                        "keepalives_interval": 10,
                        "keepalives_count": 5,
                    },
                )
                self._direct_engine = create_engine(
                    direct_url,
                    pool_pre_ping=True,
                    connect_args={"connect_timeout": 10},
                )
                self.engine_label = "PostgreSQL (Neon)"

        self._session_factory = sessionmaker(
            bind=self._runtime_engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    @property
    def runtime_engine(self) -> Engine:
        self._build_engines()
        return self._runtime_engine

    @property
    def direct_engine(self) -> Engine:
        self._build_engines()
        return self._direct_engine

    def reset_for_tests(self) -> None:
        """Dispose existing engines so tests switching DATABASE_URL/APP_ENV get clean pools."""
        if self._runtime_engine is not None:
            self._runtime_engine.dispose()
        if self._direct_engine is not None and self._direct_engine is not self._runtime_engine:
            self._direct_engine.dispose()
        self._runtime_engine = None
        self._direct_engine = None
        self._session_factory = None

    def init_schema(self) -> bool:
        """Ensure PostgreSQL tables (and vector extension on Postgres) exist."""
        import backend.db.models  # noqa: F401 - register ORM tables on Base.metadata

        engine = self.direct_engine
        try:
            if engine.dialect.name == "postgresql":
                with engine.begin() as conn:
                    conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            Base.metadata.create_all(bind=engine)
            if engine.dialect.name == "postgresql":
                from backend.ai.rag.vector_store import VectorBase
                VectorBase.metadata.create_all(bind=engine)
                with engine.begin() as conn:
                    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_disease_user_created ON disease_predictions (user_id, created_at)"))
                    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_risk_user_created ON risk_assessments (user_id, created_at)"))
                    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_chat_user_updated ON chat_sessions (user_id, updated_at)"))
            logger.success(f"✅ Database schema ready ({self.engine_label})")
            return True
        except Exception as e:
            logger.error(f"❌ Database initialization failed ({self.engine_label}): {e}")
            return False

    def ping(self) -> bool:
        """Verify live SQL connectivity."""
        try:
            with self.runtime_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as e:
            logger.warning(f"Database ping failed: {e}")
            return False

    def close(self) -> None:
        if self._runtime_engine is not None:
            self._runtime_engine.dispose()
        if self._direct_engine is not None and self._direct_engine is not self._runtime_engine:
            self._direct_engine.dispose()

    def session(self) -> Session:
        self._build_engines()
        return self._session_factory()

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        sess = self.session()
        try:
            yield sess
            sess.commit()
        except Exception:
            sess.rollback()
            raise
        finally:
            sess.close()


db_manager = DatabaseManager()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a pooled SQLAlchemy session."""
    sess = db_manager.session()
    try:
        yield sess
    finally:
        sess.close()
