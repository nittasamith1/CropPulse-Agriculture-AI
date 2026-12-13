"""
CropPulse – Vector Store for RAG (PostgreSQL pgvector + Local Cosine Index Fallback)
Stores 384-dim knowledge chunk embeddings idempotently using PostgreSQL + pgvector
when available, and maintains a local NumPy cosine-similarity index for offline/testing parity.
"""

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from loguru import logger
from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    String,
    Text,
    create_engine,
    select,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from pgvector.sqlalchemy import Vector

from backend.config import resolve_repo_path, settings
from backend.ai.rag.embeddings import EMBEDDING_DIM


class VectorBase(DeclarativeBase):
    pass


class KnowledgeChunkORM(VectorBase):
    """PostgreSQL + pgvector table storing chunked agricultural extension documents."""

    __tablename__ = "knowledge_chunks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    chunk_hash = Column(String(64), unique=True, nullable=False, index=True)
    source_filename = Column(String(255), nullable=False)
    source_title = Column(String(512), nullable=False)
    institution = Column(String(512), nullable=False)
    crops_json = Column(Text, nullable=False, default="[]")
    urls_json = Column(Text, nullable=False, default="[]")
    page_number = Column(Integer, nullable=True)
    chunk_index = Column(Integer, nullable=False, default=0)
    content = Column(Text, nullable=False)
    embedding = Column(Vector(EMBEDDING_DIM), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )


class PgVectorKnowledgeStore:
    """PostgreSQL + pgvector semantic vector store (pooled search + direct DDL/ingestion)."""

    backend_name = "pgvector"

    def __init__(
        self,
        database_url: Optional[str] = None,
        direct_database_url: Optional[str] = None,
    ):
        self.database_url = settings._normalize_postgres_url(
            database_url or settings.postgres_url
        )
        self.direct_database_url = settings._normalize_postgres_url(
            direct_database_url or database_url or settings.postgres_unpooled_url
        )
        self._engine = None
        self._direct_engine = None
        self._session_factory = None
        self._direct_session_factory = None

    def _get_engine(self):
        if self._engine is None:
            self._engine = create_engine(
                self.database_url,
                pool_pre_ping=True,
                pool_recycle=300,
                connect_args={"connect_timeout": 5},
            )
            self._session_factory = sessionmaker(bind=self._engine, autoflush=False, autocommit=False)
        return self._engine

    def _get_direct_engine(self):
        if self._direct_engine is None:
            self._direct_engine = create_engine(
                self.direct_database_url,
                pool_pre_ping=True,
                connect_args={"connect_timeout": 10},
            )
            self._direct_session_factory = sessionmaker(
                bind=self._direct_engine, autoflush=False, autocommit=False
            )
        return self._direct_engine

    def is_available(self) -> bool:
        """Check connectivity to PostgreSQL and availability of pgvector extension."""
        try:
            engine = self._get_engine()
            with engine.connect() as conn:
                res = conn.execute(
                    text("SELECT 1 FROM pg_available_extensions WHERE name = :ext"),
                    {"ext": "vector"},
                ).fetchone()
                return res is not None
        except Exception:
            return False

    def ensure_schema(self) -> None:
        """Enable pgvector extension, create knowledge_chunks table, and create HNSW index (direct URL)."""
        engine = self._get_direct_engine()
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        VectorBase.metadata.create_all(bind=engine)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_knowledge_chunks_embedding_hnsw "
                    "ON knowledge_chunks USING hnsw (embedding vector_cosine_ops)"
                )
            )

    def upsert_chunks(self, chunks: List[Dict[str, Any]], embeddings: np.ndarray) -> int:
        """Idempotently insert new chunks (skipping existing chunk_hash entries)."""
        self.ensure_schema()
        inserted = 0
        with self._direct_session_factory() as session:
            existing_hashes = set(
                session.execute(select(KnowledgeChunkORM.chunk_hash)).scalars().all()
            )
            for chunk, vec in zip(chunks, embeddings):
                c_hash = chunk["chunk_hash"]
                if c_hash in existing_hashes:
                    continue
                row = KnowledgeChunkORM(
                    chunk_hash=c_hash,
                    source_filename=chunk["source_filename"],
                    source_title=chunk["source_title"],
                    institution=chunk["institution"],
                    crops_json=json.dumps(chunk.get("crops", [])),
                    urls_json=json.dumps(chunk.get("urls", [])),
                    page_number=chunk.get("page_number"),
                    chunk_index=int(chunk.get("chunk_index", 0)),
                    content=chunk["content"],
                    embedding=vec.tolist(),
                )
                session.add(row)
                existing_hashes.add(c_hash)
                inserted += 1
            session.commit()
        return inserted

    def count(self) -> int:
        with self._session_factory() as session:
            return int(session.execute(text("SELECT COUNT(*) FROM knowledge_chunks")).scalar() or 0)

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 4,
        min_similarity: float = 0.35,
        crop_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Run pgvector cosine similarity search filtered by min_similarity."""
        self._get_engine()
        distance_expr = KnowledgeChunkORM.embedding.cosine_distance(query_embedding)
        stmt = (
            select(KnowledgeChunkORM, (1.0 - distance_expr).label("similarity"))
            .order_by(distance_expr.asc())
            .limit(max(top_k * 3, top_k))
        )

        results: List[Dict[str, Any]] = []
        with self._session_factory() as session:
            rows = session.execute(stmt).all()
            for orm_obj, sim in rows:
                sim_val = float(sim)
                if sim_val < min_similarity:
                    continue
                crops = json.loads(orm_obj.crops_json or "[]")
                if crop_filter and crops:
                    crop_lower = crop_filter.strip().lower()
                    crops_lower = {c.lower() for c in crops}
                    if "general" not in crops_lower and crop_lower not in crops_lower:
                        # Penalize mismatching crop chunks slightly rather than dropping completely if strong match
                        sim_val *= 0.88
                        if sim_val < min_similarity:
                            continue
                results.append(
                    {
                        "chunk_hash": orm_obj.chunk_hash,
                        "source_filename": orm_obj.source_filename,
                        "source_title": orm_obj.source_title,
                        "institution": orm_obj.institution,
                        "crops": crops,
                        "urls": json.loads(orm_obj.urls_json or "[]"),
                        "page_number": orm_obj.page_number,
                        "chunk_index": orm_obj.chunk_index,
                        "content": orm_obj.content,
                        "similarity": round(sim_val, 4),
                    }
                )
        results.sort(key=lambda r: r["similarity"], reverse=True)
        return results[:top_k]

    def search_lexical(
        self,
        query: str,
        top_k: int = 4,
        min_similarity: float = 0.08,
        crop_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Lightweight ~1 MB TF-IDF cosine retrieval fallback when SentenceTransformer
        is disabled in memory-constrained cloud runtimes (e.g. Render 512 MB).
        """
        if not self._loaded:
            self._load()
        if not self._chunks or not (query or "").strip():
            return []

        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import linear_kernel

        if self._tfidf_vectorizer is None or self._tfidf_matrix is None:
            docs = [
                f"{c.get('source_title', '')} {' '.join(c.get('crops', []))} {c.get('content', '')}"
                for c in self._chunks
            ]
            self._tfidf_vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
            self._tfidf_matrix = self._tfidf_vectorizer.fit_transform(docs)

        q_vec = self._tfidf_vectorizer.transform([query.strip()])
        sims = linear_kernel(self._tfidf_matrix, q_vec).ravel()
        ranked_indices = np.argsort(sims)[::-1]

        results: List[Dict[str, Any]] = []
        for idx in ranked_indices:
            sim_val = float(sims[int(idx)])
            chunk = self._chunks[int(idx)]
            crops = chunk.get("crops", [])
            if crop_filter and crops:
                crop_lower = crop_filter.strip().lower()
                crops_lower = {c.lower() for c in crops}
                if "general" not in crops_lower and crop_lower not in crops_lower:
                    sim_val *= 0.85
            if sim_val < min_similarity:
                continue
            results.append({**chunk, "similarity": round(sim_val, 4)})
            if len(results) >= top_k * 2:
                break

        results.sort(key=lambda r: r["similarity"], reverse=True)
        return results[:top_k]


class LocalKnowledgeVectorStore:
    """
    Persistent local NumPy cosine-similarity mirror stored in ai_models/saved_models/.
    Provides identical retrieval semantics when PostgreSQL + pgvector is offline or
    during isolated unit testing.
    """

    backend_name = "local_cosine_index"

    def __init__(
        self,
        index_path: str = "./ai_models/saved_models/knowledge_index.npz",
        metadata_path: str = "./ai_models/saved_models/knowledge_chunks.json",
    ):
        self.index_path = resolve_repo_path(index_path)
        self.metadata_path = resolve_repo_path(metadata_path)
        self._chunks: List[Dict[str, Any]] = []
        self._embeddings: Optional[np.ndarray] = None
        self._tfidf_vectorizer = None
        self._tfidf_matrix = None
        self._loaded = False

    def _load(self) -> None:
        if os.path.exists(self.index_path) and os.path.exists(self.metadata_path):
            with open(self.metadata_path, "r", encoding="utf-8") as f:
                self._chunks = json.load(f)
            data = np.load(self.index_path)
            self._embeddings = np.asarray(data["embeddings"], dtype=np.float32)
        else:
            self._chunks = []
            self._embeddings = np.zeros((0, EMBEDDING_DIM), dtype=np.float32)
        self._tfidf_vectorizer = None
        self._tfidf_matrix = None
        self._loaded = True

    def upsert_chunks(self, chunks: List[Dict[str, Any]], embeddings: np.ndarray) -> int:
        if not self._loaded:
            self._load()

        existing_hashes = {c["chunk_hash"] for c in self._chunks}
        new_chunks: List[Dict[str, Any]] = []
        new_vecs: List[np.ndarray] = []

        for chunk, vec in zip(chunks, embeddings):
            if chunk["chunk_hash"] in existing_hashes:
                continue
            existing_hashes.add(chunk["chunk_hash"])
            new_chunks.append(chunk)
            new_vecs.append(np.asarray(vec, dtype=np.float32))

        if new_chunks:
            new_matrix = np.vstack(new_vecs)
            if self._embeddings is None or len(self._embeddings) == 0:
                self._embeddings = new_matrix
            else:
                self._embeddings = np.vstack([self._embeddings, new_matrix])
            self._chunks.extend(new_chunks)

            os.makedirs(os.path.dirname(self.index_path) or ".", exist_ok=True)
            np.savez_compressed(self.index_path, embeddings=self._embeddings)
            with open(self.metadata_path, "w", encoding="utf-8") as f:
                json.dump(self._chunks, f, indent=2)

        return len(new_chunks)

    def count(self) -> int:
        if not self._loaded:
            self._load()
        return len(self._chunks)

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 4,
        min_similarity: float = 0.35,
        crop_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        if not self._loaded:
            self._load()
        if not self._chunks or self._embeddings is None or len(self._embeddings) == 0:
            return []

        q = np.asarray(query_embedding, dtype=np.float32)
        q_norm = np.linalg.norm(q)
        if q_norm > 0:
            q = q / q_norm

        sims = self._embeddings @ q
        ranked_indices = np.argsort(sims)[::-1]

        results: List[Dict[str, Any]] = []
        for idx in ranked_indices:
            sim_val = float(sims[int(idx)])
            chunk = self._chunks[int(idx)]
            crops = chunk.get("crops", [])
            if crop_filter and crops:
                crop_lower = crop_filter.strip().lower()
                crops_lower = {c.lower() for c in crops}
                if "general" not in crops_lower and crop_lower not in crops_lower:
                    sim_val *= 0.88
            if sim_val < min_similarity:
                continue
            results.append({**chunk, "similarity": round(sim_val, 4)})
            if len(results) >= top_k * 2:
                break

        results.sort(key=lambda r: r["similarity"], reverse=True)
        return results[:top_k]

    def search_lexical(
        self,
        query: str,
        top_k: int = 4,
        min_similarity: float = 0.08,
        crop_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Lightweight ~1 MB TF-IDF cosine retrieval fallback when SentenceTransformer
        is disabled in memory-constrained cloud runtimes (e.g. Render 512 MB).
        """
        if not self._loaded:
            self._load()
        if not self._chunks or not (query or "").strip():
            return []

        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import linear_kernel

        if self._tfidf_vectorizer is None or self._tfidf_matrix is None:
            docs = [
                f"{c.get('source_title', '')} {' '.join(c.get('crops', []))} {c.get('content', '')}"
                for c in self._chunks
            ]
            self._tfidf_vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
            self._tfidf_matrix = self._tfidf_vectorizer.fit_transform(docs)

        q_vec = self._tfidf_vectorizer.transform([query.strip()])
        sims = linear_kernel(self._tfidf_matrix, q_vec).ravel()
        ranked_indices = np.argsort(sims)[::-1]

        results: List[Dict[str, Any]] = []
        for idx in ranked_indices:
            sim_val = float(sims[int(idx)])
            chunk = self._chunks[int(idx)]
            crops = chunk.get("crops", [])
            if crop_filter and crops:
                crop_lower = crop_filter.strip().lower()
                crops_lower = {c.lower() for c in crops}
                if "general" not in crops_lower and crop_lower not in crops_lower:
                    sim_val *= 0.85
            if sim_val < min_similarity:
                continue
            results.append({**chunk, "similarity": round(sim_val, 4)})
            if len(results) >= top_k * 2:
                break

        results.sort(key=lambda r: r["similarity"], reverse=True)
        return results[:top_k]


_pg_store_singleton: Optional[PgVectorKnowledgeStore] = None
_local_store_singleton: Optional[LocalKnowledgeVectorStore] = None
_pg_status_cache: Dict[str, Any] = {"checked_at": 0.0, "use_pg": False}


def select_active_vector_store(prefer_pgvector: bool = True):
    """Select cached PgVectorKnowledgeStore when reachable, otherwise LocalKnowledgeVectorStore."""
    import time
    from backend.ai.rag.embeddings import embedding_service

    global _pg_store_singleton, _local_store_singleton

    if _local_store_singleton is None:
        _local_store_singleton = LocalKnowledgeVectorStore()

    if not prefer_pgvector or settings.APP_ENV == "testing" or embedding_service.is_tfidf_only_mode():
        return _local_store_singleton

    if _pg_store_singleton is None:
        _pg_store_singleton = PgVectorKnowledgeStore()

    now = time.monotonic()
    if now - _pg_status_cache["checked_at"] < 60.0:
        return _pg_store_singleton if _pg_status_cache["use_pg"] else _local_store_singleton

    use_pg = False
    if _pg_store_singleton.is_available():
        try:
            use_pg = _pg_store_singleton.count() > 0
        except Exception:
            use_pg = False

    _pg_status_cache["checked_at"] = now
    _pg_status_cache["use_pg"] = use_pg
    return _pg_store_singleton if use_pg else _local_store_singleton
