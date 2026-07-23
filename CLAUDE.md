# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

RegistroConecta (v2.0.0) is a Flask-based RAG (Retrieval Augmented Generation) system specialized for SUNARP (Superintendencia Nacional de los Registros Públicos) regulatory documents in Spanish. It processes PDF documents, indexes them in ChromaDB with multilingual embeddings, and answers questions via the DeepSeek Chat API. The bot persona is named "Regi".

There is also a companion `student-api/` service — a separate Node.js/Express REST API for student record management (uses MongoDB via Mongoose). It runs independently and is not part of the RAG pipeline.

## Commands

```bash
# Install dependencies (activate venv first)
venv\Scripts\activate
pip install -r requirements.txt

# Run the development server
python app.py

# Run all tests
python -m unittest discover tests/

# Run a single test file
python -m unittest tests/test_complete_flow.py

# Reset ChromaDB (clears all indexed documents)
python src/reset_chromadb.py
```

Environment variables (`.env`): `DEEPSEEK_API_KEY`, `FLASK_HOST`, `FLASK_PORT`, `FLASK_ENV`.

## Architecture

### Data flow

```
PDF files (data/pdfs/)
  → PDFProcessor: analyze structure, extract text per page
    → TextProcessor: paragraph detection, header/footer removal, chunk into 50-140 word segments
      → ChromaManager: embed with multilingual MiniLM, store in ChromaDB (data/chroma_db/)
        → SQLite: record book metadata (data/chroma_db/books_metadata.db)

User question
  → ChromaManager.search_documents(): semantic similarity search (top_k=3)
    → RAGSystem: relevance rescoring with legal term boosts, context building
      → DeepSeekClient: generate answer via deepseek-chat API (temp=0.1)
        → Response with citations and sources
```

### Key components (`src/`)

| File | Role |
|------|------|
| `rag_system.py` | Orchestrator: coordinates all components, manages in-memory query cache (5-min TTL), rescores results with legal term boosts, builds structured context |
| `chroma_manager.py` | ChromaDB wrapper: persists to `data/chroma_db/`, collection `sunarp_documents`, deduplicates chunk IDs on insert |
| `embedding_service.py` | Singleton `SentenceTransformer` using `paraphrase-multilingual-MiniLM-L12-v2` |
| `pdf_processor.py` | Multi-strategy PDF extraction: auto-selects pdfplumber (primary) vs PyPDF2 (fallback) vs hybrid based on PDF structure analysis |
| `text_processor.py` | Paragraph-based chunking (50–140 words target); strips SUNARP-specific headers ("Tribunal Registral", "Precedentes de Observancia Obligatoria", "Acuerdos Plenarios") and page number footers |
| `deepseek_client.py` | DeepSeek Chat API client with CircuitBreaker (CLOSED/OPEN/HALF_OPEN); falls back to extracting relevant lines from context if API fails |
| `database_manager.py` | SQLite for book metadata (pages, chunks, quality scores); database lives inside `data/chroma_db/` |

### Flask API (`app.py`)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/` | GET | Dashboard (renders `templates/index.html`) |
| `/ask` | POST | Ask a question: `{"question": "...", "use_cache": true}` |
| `/upload-pdf` | POST | Upload and immediately index a single PDF |
| `/process-pdfs` | POST | Reprocess all PDFs: `{"strategy": "balanced\|fast\|thorough"}` |
| `/system-status` | GET | Full component health + cache metrics (ISO 25010 T1) |
| `/health` | GET | Circuit breaker status (ISO 25010 T2) |
| `/clear-cache` | POST | Flush in-memory query cache |
| `/api/pdfs` | GET | List available PDFs |

### Processing strategies

`RAGSystem.process_and_index_pdfs(strategy=...)`:
- `fast`: sequential, minimal filtering
- `balanced` (default): filters chunks by quality score ≥ 0.3, word count ≥ 10, length ≥ 50 chars
- `thorough`: deeper extraction via `_process_pdfs_thorough`

Chunks are indexed in batches of 50 documents.

### Relevance scoring in `rag_system.py`

Base score comes from ChromaDB cosine distance (`1 - distance/2.0`). `_calculate_question_relevance()` boosts scores for:
- Question-term matches in chunk text (+0.08–0.15 per term)
- Legal terms appearing in both question and chunk: `nulidad`, `mandato`, `judicial`, `inscripción`, `resolución`, `artículo`, `ley` (+0.20 each)

Chunks with relevance < 0.3 are filtered; if none pass, the top 3 by score are used.

## Configuration (`config.py`)

All runtime settings load from `.env` via `python-dotenv`:

| Key | Default | Notes |
|-----|---------|-------|
| `DEEPSEEK_API_KEY` | (required) | From `.env` |
| `EMBEDDING_MODEL` | `paraphrase-multilingual-MiniLM-L12-v2` | Downloaded on first run |
| `LLM_MODEL` | `deepseek-chat` | |
| `TOP_K_RESULTS` | `3` | Semantic search results |
| `CHUNK_SIZE` | `500` | Legacy; actual chunking is paragraph-based (50–140 words) |

Data directories (`data/pdfs/`, `data/chroma_db/`) are created automatically.

## Microservices (branch: RAG-arquitectura)

The `RAG-arquitectura` branch refactors the monolith into four FastAPI microservices:

| Service | Port | Dockerfile context |
|---------|------|--------------------|
| `ms-gateway` | 8000 | `./ms-gateway` (self-contained) |
| `ms-ingesta` | 8001 | project root (needs `src/`, `config.py`) |
| `ms-consulta` | 8002 | project root |
| `ms-metadatos` | 8003 | project root |

Each `ms-*/main.py` uses `sys.path.insert(0, "..")` to import from the shared `src/` directory.
Orchestrated with `docker-compose.yml` + `docker-compose.override.yml` (hot-reload for dev).

### Frontend (single-origin via gateway)

The web client is served **by the gateway itself**, so UI and API share one origin (`:8000`) — no CORS, all JS calls are relative paths:

- `GET /` → serves `ms-gateway/static/index.html` (the "Regi" UI). The architecture-discovery JSON that used to live at `/` moved to `GET /info`.
- The frontend feeds from the microservices: dashboard ← `GET /metadata/stats`, chat ← `POST /query/ask`, upload ← `POST /documents`, reprocess ← `PUT /documents/reprocess`, clear cache ← `DELETE /query/cache`.
- The Dockerfile copies `static/` into the image; the override mounts `./ms-gateway/static` for hot-reload.
- The Flask monolith (`app.py` + `templates/index.html`) is **no longer the UI path** — kept as v1 reference. `ms-estudiantes` (Node, `:3000`) is **not** proxied by the gateway; consume it directly.

`ms-ingesta._process_single_pdf` records full book metadata in SQLite: `total_pages` (distinct pages), `chunk_quality_score` (mean of chunk scores), `file_size_mb`, and `processing_time_seconds` — not just chunk count.

## Domain notes

- All content is in Spanish; the embedding model is specifically chosen to be multilingual.
- SUNARP documents have consistent headers ("Tribunal Registral") and footers ("Página N de M") that `TextProcessor` strips during ingestion.
- The system only answers from indexed content — it is explicitly instructed not to hallucinate via the DeepSeek system prompt.
- ChromaDB is **local and persistent**; clearing requires either `src/reset_chromadb.py` or calling `ChromaManager.clear_collection()`.
