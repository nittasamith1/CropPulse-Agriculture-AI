# Phase 6 — LLM & Retrieval-Augmented Generation (AI Farmer Assistant)

**Goal:** Build the Gemini-powered conversational AI Farmer Assistant grounded in trusted agricultural documents stored in **PostgreSQL + pgvector** using **Sentence Transformers**.

---

## 1. Objectives
1. Collect trusted agricultural documents (university extension guides, government publications, verified crop disease references) into `knowledge_base/`.
2. Build an ingestion pipeline: PDF/text extraction -> cleaning -> chunking -> embedding generation (**Sentence Transformers**) -> storage in **PostgreSQL (`pgvector`)**.
3. Implement semantic vector retrieval with relevance thresholds so weak/irrelevant matches are filtered out.
4. Integrate the **Gemini API** (`google-genai`) to generate simple-language, farmer-friendly responses grounded in retrieved context and citations.
5. Enforce strict safety guardrails: no unsupported pesticide prescriptions, no fabricated dosages, no confirmed diagnosis from text alone, and clear separation between retrieved evidence and general guidance.

---

## 2. End-to-End RAG + Assistant Flow

```text
Farmer Query + (Optional) Recent Disease/Risk Context
    |
    +--> [Phase 5 NLP Intent Classifier] -> Detected intent (e.g., treatment_information)
    |
    +--> [Query Embedding (Sentence Transformers)]
    |
    +--> [pgvector Similarity Search (cosine distance + threshold)]
    |       +--> Top-K Relevant Chunks + Source Metadata (Title, Org, Page/Section)
    |
    +--> [Prompt Assembly + Safety Guardrails]
    |       - Detected intent & crop context
    |       - Retrieved document chunks (or explicit "No verified document found")
    |       - Conversation history (for follow-ups)
    |
    +--> [Gemini API] -> Simple-language response + Citations + Caution disclaimer
```

---

## 3. Detailed Tasks
1. **Knowledge Corpus (`knowledge_base/`):**
   - Organize trusted PDFs/Markdown guides with a `manifest.json` tracking title, source institution, crop coverage, and URL/citation.
2. **Document Ingestion & Chunking (`backend/ai/rag/ingest.py`):**
   - Extract text cleanly from PDFs (`pypdf`) and `.txt`/`.md` files.
   - Normalize whitespace, strip headers/footers, and split into overlapping chunks (e.g., 400–600 tokens with 80-token overlap) preserving source metadata (`source_title`, `institution`, `page_number`, `crop`).
3. **Embeddings & pgvector Storage (`backend/ai/rag/vector_store.py`):**
   - Use a lightweight, accurate Sentence Transformer model (e.g., `all-MiniLM-L6-v2`, 384 dims) to embed chunks.
   - Store embeddings in PostgreSQL `knowledge_chunks` table using `pgvector` `VECTOR(384)` with an HNSW or IVFFlat cosine index.
   - Make ingestion idempotent (hashing document contents to avoid duplicate chunks).
4. **Retriever & Grounding Logic (`backend/ai/rag/retriever.py`):**
   - Retrieve top-K chunks filtering by minimum cosine similarity threshold.
   - Explicitly flag `evidence_available: bool` so the LLM knows when reliable documentation is missing.
5. **Gemini Assistant (`backend/ai/llm/assistant.py`):**
   - Use the `google-genai` SDK with structured system instructions enforcing:
     - Simple, jargon-free farmer language.
     - Explicit distinction between *retrieved evidence* (with references) and *general precautions*.
     - Refusal to invent chemical dosages, banned/unsupported pesticides, or confirmed diagnoses without an analyzed image.
     - Context-aware follow-up handling (e.g., explaining a user's recent EfficientNet-B0 + Grad-CAM diagnosis or ML risk result).

---

## 4. Deliverable & Exit Criteria
- Populated `knowledge_base/` and working idempotent ingestion CLI (`python -m backend.ai.rag.ingest`).
- PostgreSQL `pgvector` retrieval verified with sample farmer queries.
- Gemini assistant service tested on all 5 intent categories, disease result explanation, follow-up turns, and "no-evidence-available" fallback cases.
