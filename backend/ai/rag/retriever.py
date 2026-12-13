"""
CropPulse – Semantic RAG Retriever
Embeds farmer questions, queries pgvector (or local cosine index mirror), filters by
minimum similarity threshold, and flags whether verified evidence is available.
"""

from typing import Any, Dict, List, Optional

from backend.config import settings
from backend.ai.rag.embeddings import EmbeddingModelNotAvailableError, embedding_service
from backend.ai.rag.vector_store import LocalKnowledgeVectorStore, select_active_vector_store


class RAGRetriever:
    """Retrieves top-K verified agricultural document chunks for grounded assistance."""

    def __init__(self, embedder=embedding_service, vector_store=None):
        self.embedder = embedder
        self._explicit_store = vector_store

    def _get_store(self):
        if self._explicit_store is not None:
            return self._explicit_store
        return select_active_vector_store(prefer_pgvector=True)

    def retrieve(
        self,
        query: str,
        crop: Optional[str] = None,
        top_k: Optional[int] = None,
        min_similarity: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Search vector store and return grounded chunks + citation metadata."""
        if not isinstance(query, str) or not query.strip():
            return {
                "query": "",
                "evidence_available": False,
                "storage_backend": "none",
                "chunks": [],
                "citations": [],
            }

        k = top_k if top_k is not None else settings.RAG_TOP_K
        threshold = min_similarity if min_similarity is not None else settings.RAG_SIMILARITY_THRESHOLD

        store = self._get_store()
        backend_name = getattr(store, "backend_name", "unknown")
        try:
            query_vec = self.embedder.embed_query(query.strip())
            matches = store.search(
                query_embedding=query_vec,
                top_k=k,
                min_similarity=threshold,
                crop_filter=crop,
            )
        except EmbeddingModelNotAvailableError:
            lexical_store = (
                store
                if isinstance(store, LocalKnowledgeVectorStore)
                else LocalKnowledgeVectorStore()
            )
            backend_name = "local_tfidf_fallback"
            matches = lexical_store.search_lexical(
                query=query.strip(),
                top_k=k,
                min_similarity=0.08,
                crop_filter=crop,
            )

        # Unique citation summaries ordered by highest match relevance
        seen_titles = set()
        citations: List[Dict[str, Any]] = []
        for m in matches:
            title = m["source_title"]
            if title not in seen_titles:
                seen_titles.add(title)
                citations.append(
                    {
                        "source_title": title,
                        "institution": m["institution"],
                        "urls": m.get("urls", []),
                        "top_similarity": m["similarity"],
                    }
                )

        return {
            "query": query.strip(),
            "evidence_available": len(matches) > 0,
            "storage_backend": backend_name,
            "min_similarity_threshold": threshold,
            "chunks": matches,
            "citations": citations,
        }


rag_retriever = RAGRetriever()
