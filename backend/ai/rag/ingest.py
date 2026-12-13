"""
CropPulse – Agricultural Knowledge Ingestion & Chunking Pipeline
Extracts text from Markdown, text, and PDF extension documents in knowledge_base/,
splits into overlapping semantic chunks, generates SentenceTransformer embeddings,
and stores them idempotently into PostgreSQL (pgvector) and the local cosine index mirror.

Usage:
    python -m backend.ai.rag.ingest
"""

import argparse
import hashlib
import json
import os
import re
from typing import Any, Dict, List, Optional

from langchain_text_splitters import RecursiveCharacterTextSplitter
from loguru import logger
from pypdf import PdfReader

from backend.ai.rag.embeddings import embedding_service
from backend.ai.rag.vector_store import LocalKnowledgeVectorStore, PgVectorKnowledgeStore


def _clean_text(raw: str) -> str:
    """Normalize line endings, strip excessive whitespace, and remove non-printable chars."""
    cleaned = raw.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _extract_document_segments(filepath: str) -> List[Dict[str, Any]]:
    """Extract clean text segments (preserving PDF page numbers) from .md, .txt, or .pdf."""
    ext = os.path.splitext(filepath)[1].lower()
    if ext in {".md", ".txt"}:
        with open(filepath, "r", encoding="utf-8") as f:
            text = _clean_text(f.read())
        return [{"text": text, "page_number": None}] if text else []

    if ext == ".pdf":
        reader = PdfReader(filepath)
        segments: List[Dict[str, Any]] = []
        for page_idx, page in enumerate(reader.pages, start=1):
            page_text = _clean_text(page.extract_text() or "")
            if page_text:
                segments.append({"text": page_text, "page_number": page_idx})
        return segments

    logger.warning(f"Skipping unsupported knowledge file extension: {filepath}")
    return []


def load_and_chunk_corpus(
    knowledge_dir: str = "./knowledge_base",
    chunk_size: int = 900,
    chunk_overlap: int = 160,
) -> List[Dict[str, Any]]:
    """Load manifest.json and corpus files, split into overlapping chunks with metadata."""
    manifest_path = os.path.join(knowledge_dir, "manifest.json")
    manifest_map: Dict[str, Dict[str, Any]] = {}

    if os.path.exists(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as f:
            for entry in json.load(f):
                manifest_map[entry["filename"]] = entry

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n## ", "\n### ", "\n\n", "\n- ", "\n", ". ", " "],
    )

    chunks: List[Dict[str, Any]] = []
    files = sorted(os.listdir(knowledge_dir))
    for fname in files:
        if fname == "manifest.json":
            continue
        ext = os.path.splitext(fname)[1].lower()
        if ext not in {".md", ".txt", ".pdf"}:
            continue

        fpath = os.path.join(knowledge_dir, fname)
        meta = manifest_map.get(fname, {})
        source_title = meta.get("title", fname)
        institution = meta.get("institution", "Verified Agricultural Reference")
        crops = meta.get("crops", ["General"])
        urls = meta.get("urls", [])

        segments = _extract_document_segments(fpath)
        chunk_counter = 0
        for seg in segments:
            pieces = splitter.split_text(seg["text"])
            for piece in pieces:
                piece_clean = piece.strip()
                if len(piece_clean) < 40:
                    continue
                hash_input = f"{fname}|{seg['page_number']}|{chunk_counter}|{piece_clean}".encode("utf-8")
                chunk_hash = hashlib.sha256(hash_input).hexdigest()
                chunks.append(
                    {
                        "chunk_hash": chunk_hash,
                        "source_filename": fname,
                        "source_title": source_title,
                        "institution": institution,
                        "crops": crops,
                        "urls": urls,
                        "page_number": seg["page_number"],
                        "chunk_index": chunk_counter,
                        "content": piece_clean,
                    }
                )
                chunk_counter += 1

    return chunks


def ingest_knowledge_base(
    knowledge_dir: str = "./knowledge_base",
    index_path: str = "./ai_models/saved_models/knowledge_index.npz",
    metadata_path: str = "./ai_models/saved_models/knowledge_chunks.json",
    embedder=embedding_service,
    sync_pgvector: bool = True,
) -> Dict[str, Any]:
    """Ingest and embed all agricultural knowledge chunks idempotently."""
    chunks = load_and_chunk_corpus(knowledge_dir=knowledge_dir)
    if not chunks:
        return {"total_chunks": 0, "local_inserted": 0, "pgvector_inserted": 0, "pgvector_synced": False}

    texts = [c["content"] for c in chunks]
    embeddings = embedder.embed_texts(texts)

    local_store = LocalKnowledgeVectorStore(index_path=index_path, metadata_path=metadata_path)
    local_inserted = local_store.upsert_chunks(chunks, embeddings)

    pgvector_inserted = 0
    pgvector_synced = False
    if sync_pgvector:
        pg_store = PgVectorKnowledgeStore()
        if pg_store.is_available():
            try:
                pgvector_inserted = pg_store.upsert_chunks(chunks, embeddings)
                pgvector_synced = True
            except Exception as e:
                logger.warning(f"⚠️ PostgreSQL pgvector sync skipped ({e}); local index active.")

    return {
        "total_chunks": len(chunks),
        "local_inserted": local_inserted,
        "local_total": local_store.count(),
        "pgvector_synced": pgvector_synced,
        "pgvector_inserted": pgvector_inserted,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest CropPulse agricultural knowledge base")
    parser.add_argument("--dir", default="./knowledge_base")
    parser.add_argument("--no-pg", action="store_true")
    args = parser.parse_args()

    summary = ingest_knowledge_base(knowledge_dir=args.dir, sync_pgvector=not args.no_pg)
    print(json.dumps(summary, indent=2))
