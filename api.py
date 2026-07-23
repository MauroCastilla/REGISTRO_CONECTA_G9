"""FastAPI REST API for RegistroConecta RAG system."""

import logging
import os
import shutil
import time
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from config import Config
from src.rag_system import RAGSystem

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 16 * 1024 * 1024  # 16 MB

# ---------------------------------------------------------------------------
# Application state
# ---------------------------------------------------------------------------

_rag: Optional[RAGSystem] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _rag
    os.makedirs(Config.PDFS_DIR, exist_ok=True)
    os.makedirs(Config.CHROMA_DIR, exist_ok=True)
    _rag = RAGSystem(
        {
            "processing_mode": "balanced",
            "chunk_strategy": "adaptive",
            "enable_cache": True,
            "max_workers": 2,
            "min_chunk_quality": 0.3,
        }
    )
    logger.info("RAGSystem initialized")
    yield
    _rag = None


app = FastAPI(
    title="RegistroConecta API",
    description="RAG system for SUNARP regulatory documents in Spanish.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Error model and helpers
# ---------------------------------------------------------------------------

# Machine-readable codes for programmatic error handling
_STATUS_CODES = {
    400: "BAD_REQUEST",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    422: "UNPROCESSABLE_ENTITY",
    500: "INTERNAL_ERROR",
    502: "BAD_GATEWAY",
    503: "SERVICE_UNAVAILABLE",
}


class ErrorResponse(BaseModel):
    """Uniform error envelope returned by every non-2xx response."""
    detail: str
    code: str
    timestamp: str


def _err(status_code: int, detail: str, code: str) -> None:
    """Raise an HTTPException that the handler below will format uniformly."""
    raise HTTPException(
        status_code=status_code,
        detail={"detail": detail, "code": code},
    )


def _ts() -> str:
    return datetime.now().isoformat()


# ---------------------------------------------------------------------------
# Global exception handlers
# ---------------------------------------------------------------------------


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Format all HTTPExceptions — including FastAPI internals — with our envelope."""
    if isinstance(exc.detail, dict) and "detail" in exc.detail:
        body = {**exc.detail, "timestamp": _ts()}
    else:
        body = {
            "detail": str(exc.detail),
            "code": _STATUS_CODES.get(exc.status_code, "HTTP_ERROR"),
            "timestamp": _ts(),
        }
    return JSONResponse(status_code=exc.status_code, content=body)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """
    Flatten Pydantic v2 validation errors into a single readable string.
    Default FastAPI format returns a list; this gives a cleaner client message.
    """
    parts = []
    for error in exc.errors():
        loc = " → ".join(str(l) for l in error["loc"] if l not in ("body", "query"))
        parts.append(f"{loc}: {error['msg']}" if loc else error["msg"])
    return JSONResponse(
        status_code=422,
        content={
            "detail": "; ".join(parts) or "Invalid request data",
            "code": "VALIDATION_ERROR",
            "timestamp": _ts(),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all for bugs that escape the route handlers."""
    logger.error(
        "Unhandled exception on %s %s: %s",
        request.method,
        request.url.path,
        exc,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An unexpected error occurred",
            "code": "INTERNAL_ERROR",
            "timestamp": _ts(),
        },
    )


# ---------------------------------------------------------------------------
# Dependency
# ---------------------------------------------------------------------------


def get_rag() -> RAGSystem:
    if _rag is None:
        _err(503, "RAG system is not initialized. Retry in a few seconds.", "RAG_UNAVAILABLE")
    return _rag  # type: ignore[return-value]  # _err always raises


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------


class QuestionRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        examples=["¿Qué es la nulidad registral?"],
    )
    use_cache: bool = Field(True, description="Return cached answer when available")


class DocumentUploadResponse(BaseModel):
    book_id: str
    filename: str
    chunks_indexed: int
    indexing_success: bool
    processing_time_seconds: float
    timestamp: str


class DocumentListResponse(BaseModel):
    books: list
    count: int
    total_chunks_in_index: int
    timestamp: str


class CacheStatusResponse(BaseModel):
    cached_responses: int
    cache_ttl_seconds: int
    cache_enabled: bool
    timestamp: str


# Shared responses block reused across endpoints
_ERR_503 = {503: {"model": ErrorResponse, "description": "RAG system not available"}}
_ERR_500 = {500: {"model": ErrorResponse, "description": "Internal server error"}}


# ---------------------------------------------------------------------------
# DOCUMENTS — Create / Read / Update / Delete
# ---------------------------------------------------------------------------


@app.post(
    "/documents",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Documents"],
    summary="Upload and index a PDF (Create)",
    responses={
        400: {"model": ErrorResponse, "description": "Not a PDF, empty file, or invalid filename"},
        409: {"model": ErrorResponse, "description": "A document with that name already exists"},
        413: {"model": ErrorResponse, "description": "File exceeds the 16 MB upload limit"},
        422: {"model": ErrorResponse, "description": "PDF has no extractable text"},
        **_ERR_500,
        **_ERR_503,
    },
)
def upload_document(
    file: UploadFile = File(..., description="PDF file to process and index"),
    rag_sys: RAGSystem = Depends(get_rag),
) -> DocumentUploadResponse:
    """
    Save a PDF to `data/pdfs/`, extract paragraphs, embed them, and store in
    ChromaDB. Also registers book metadata in SQLite.
    """
    # --- Input validation ---
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        _err(400, "Only PDF files are accepted (.pdf extension required)", "FILE_NOT_PDF")

    safe_name = os.path.basename(file.filename)
    if not safe_name:
        _err(400, "Could not derive a safe filename from the upload", "INVALID_FILENAME")

    # Check file size before writing to disk
    file.file.seek(0, 2)
    upload_size = file.file.tell()
    file.file.seek(0)

    if upload_size == 0:
        _err(400, "Uploaded file is empty", "FILE_EMPTY")
    if upload_size > MAX_UPLOAD_BYTES:
        mb = upload_size / (1024 * 1024)
        _err(413, f"File is {mb:.1f} MB — the limit is 16 MB", "FILE_TOO_LARGE")

    file_path = os.path.join(Config.PDFS_DIR, safe_name)

    # Prevent silent overwrites of already-indexed documents
    if os.path.exists(file_path):
        _err(
            409,
            f"'{safe_name}' is already indexed. "
            "Delete it first via DELETE /documents/{book_id} or rename the file.",
            "FILE_ALREADY_EXISTS",
        )

    # --- Processing ---
    try:
        with open(file_path, "wb") as dest:
            shutil.copyfileobj(file.file, dest)

        start = time.time()
        chunks = rag_sys.pdf_processor.extract_text_with_structure(file_path, "adaptive")
        valid_chunks = [
            c for c in chunks
            if c.get("word_count", 0) >= 10 and len(c.get("text", "").strip()) >= 50
        ]

        if not valid_chunks:
            os.remove(file_path)
            _err(422, "No extractable text found in the PDF (scanned image or empty document?)", "NO_TEXT_EXTRACTED")

        indexing = rag_sys._index_chunks(valid_chunks)
        if not indexing.get("success"):
            os.remove(file_path)
            _err(500, f"Text was extracted but indexing into ChromaDB failed: {indexing.get('error', 'unknown error')}", "INDEXING_FAILED")

        # _generate_book_id lives on ChromaManager, not RAGSystem
        book_id = rag_sys.chroma_manager._generate_book_id(safe_name)

        db_result = rag_sys.db_manager.register_book(
            {
                "book_id": book_id,
                "book_name": safe_name,
                "file_path": file_path,
                "total_chunks": len(valid_chunks),
                "status": "processed",
            }
        )
        if not db_result.get("success"):
            logger.warning("Document indexed but metadata registration failed: %s", db_result.get("error"))

        return DocumentUploadResponse(
            book_id=book_id,
            filename=safe_name,
            chunks_indexed=len(valid_chunks),
            indexing_success=True,
            processing_time_seconds=round(time.time() - start, 2),
            timestamp=_ts(),
        )

    except HTTPException:
        raise
    except Exception as exc:
        if os.path.exists(file_path):
            os.remove(file_path)
        logger.error("Unexpected error uploading '%s': %s", safe_name, exc, exc_info=True)
        _err(500, f"Processing failed for '{safe_name}': {exc}", "PROCESSING_ERROR")


@app.get(
    "/documents",
    response_model=DocumentListResponse,
    tags=["Documents"],
    summary="List all indexed documents (Read)",
    responses={**_ERR_500, **_ERR_503},
)
def list_documents(
    limit: int = Query(50, ge=1, le=200, description="Max number of books to return"),
    rag_sys: RAGSystem = Depends(get_rag),
) -> DocumentListResponse:
    """Return all books registered in SQLite and the total chunk count in ChromaDB."""
    try:
        books = rag_sys.db_manager.get_books_list(limit=limit)
    except Exception as exc:
        logger.error("Database error listing documents: %s", exc, exc_info=True)
        _err(500, "Failed to retrieve document list from the database", "DATABASE_ERROR")

    try:
        chroma_stats = rag_sys.chroma_manager.get_collection_stats()
    except Exception as exc:
        logger.warning("Could not retrieve ChromaDB stats: %s", exc)
        chroma_stats = {}

    return DocumentListResponse(
        books=books,  # type: ignore[arg-type]
        count=len(books),  # type: ignore[arg-type]
        total_chunks_in_index=chroma_stats.get("total_documents", 0),
        timestamp=_ts(),
    )


# NOTE: /documents/reprocess must be defined BEFORE /documents/{book_id}
# so FastAPI does not treat the literal "reprocess" as a book_id value.
@app.put(
    "/documents/reprocess",
    tags=["Documents"],
    summary="Re-extract and re-index all PDFs (Update)",
    responses={
        404: {"model": ErrorResponse, "description": "No PDFs found in data/pdfs/"},
        422: {"model": ErrorResponse, "description": "No valid chunks extracted from any PDF"},
        **_ERR_500,
        **_ERR_503,
    },
)
def reprocess_documents(
    strategy: str = Query(
        "balanced",
        pattern="^balanced$",
        description=(
            "Processing strategy. Only 'balanced' is implemented; "
            "'fast' and 'thorough' are not yet available in RAGSystem."
        ),
    ),
    rag_sys: RAGSystem = Depends(get_rag),
):
    """
    Re-process every PDF in `data/pdfs/` and re-index all chunks.

    Calls the extraction pipeline directly to work around the unimplemented
    `_register_processing_results` method in RAGSystem.
    """
    try:
        pdf_files = (
            [f for f in os.listdir(Config.PDFS_DIR) if f.lower().endswith(".pdf")]
            if os.path.exists(Config.PDFS_DIR)
            else []
        )
    except OSError as exc:
        _err(500, f"Could not read PDFs directory: {exc}", "FILESYSTEM_ERROR")

    if not pdf_files:
        _err(404, "No PDF files found in data/pdfs/. Upload documents first via POST /documents.", "NO_PDFS_FOUND")

    start = time.time()
    all_chunks: list = []
    details: list = []

    for pdf_file in pdf_files:
        pdf_path = os.path.join(Config.PDFS_DIR, pdf_file)
        try:
            chunks = rag_sys.pdf_processor.extract_text_with_structure(pdf_path, "adaptive")
            valid = [
                c for c in chunks
                if c.get("word_count", 0) >= 10
                and len(c.get("text", "").strip()) >= 50
                and c.get("quality_score", 0.5) >= rag_sys.config["min_chunk_quality"]
            ]
            all_chunks.extend(valid)
            details.append({"file": pdf_file, "status": "ok", "chunks": len(valid)})
        except Exception as exc:
            logger.error("Error processing '%s': %s", pdf_file, exc)
            details.append({"file": pdf_file, "status": "error", "error": str(exc)})

    if not all_chunks:
        _err(422, "No valid chunks were extracted from any PDF. Check that the files contain selectable text.", "NO_VALID_CHUNKS")

    try:
        indexing = rag_sys._index_chunks(all_chunks)
    except Exception as exc:
        logger.error("ChromaDB indexing failed: %s", exc, exc_info=True)
        _err(500, f"Extraction succeeded but indexing failed: {exc}", "INDEXING_FAILED")

    return {
        "success": True,
        "pdfs_found": len(pdf_files),
        "total_chunks_indexed": len(all_chunks),
        "indexing_success": indexing.get("success", False),  # type: ignore[union-attr]
        "processing_time_seconds": round(time.time() - start, 2),
        "strategy": strategy,
        "details": details,
        "timestamp": _ts(),
    }


@app.get(
    "/documents/{book_id}",
    tags=["Documents"],
    summary="Get metadata for a specific document (Read)",
    responses={
        404: {"model": ErrorResponse, "description": "No document with that book_id"},
        **_ERR_500,
        **_ERR_503,
    },
)
def get_document(book_id: str, rag_sys: RAGSystem = Depends(get_rag)):
    """Return the SQLite metadata record for the given book_id."""
    try:
        detail = rag_sys.db_manager.get_book_detail(book_id)
    except Exception as exc:
        logger.error("Database error fetching book '%s': %s", book_id, exc, exc_info=True)
        _err(500, "Failed to retrieve document metadata", "DATABASE_ERROR")

    if "error" in detail:  # type: ignore[operator]
        _err(404, f"No document found with book_id '{book_id}'", "DOCUMENT_NOT_FOUND")

    return detail


@app.delete(
    "/documents/{book_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Documents"],
    summary="Remove a document from the index and database (Delete)",
    responses={
        404: {"model": ErrorResponse, "description": "No document with that book_id"},
        500: {"model": ErrorResponse, "description": "SQLite delete failed"},
        **_ERR_503,
    },
)
def delete_document(book_id: str, rag_sys: RAGSystem = Depends(get_rag)):
    """
    Delete the book's chunks from ChromaDB (filtered by book name) and remove
    its metadata row from SQLite. The PDF file on disk is left untouched.
    """
    try:
        detail = rag_sys.db_manager.get_book_detail(book_id)
    except Exception as exc:
        logger.error("Database error looking up book '%s': %s", book_id, exc, exc_info=True)
        _err(500, "Failed to look up document in database", "DATABASE_ERROR")

    if "error" in detail:  # type: ignore[operator]
        _err(404, f"No document found with book_id '{book_id}'", "DOCUMENT_NOT_FOUND")

    book_name = detail.get("book_name", "")  # type: ignore[union-attr]

    # Remove all chunks for this book from ChromaDB
    if book_name:
        try:
            result = rag_sys.chroma_manager.collection.get(where={"book": book_name})
            chunk_ids = result.get("ids", [])
            if chunk_ids:
                rag_sys.chroma_manager.collection.delete(ids=chunk_ids)
                logger.info("Deleted %d chunks for '%s' from ChromaDB", len(chunk_ids), book_name)
            else:
                logger.warning("No ChromaDB chunks found for book '%s' — may have been deleted already", book_name)
        except Exception as exc:
            # ChromaDB failure is non-fatal: SQLite delete still proceeds
            logger.warning("Could not remove chunks from ChromaDB for '%s': %s", book_name, exc)

    db_result = rag_sys.db_manager.delete_book(book_id)
    if not db_result.get("success"):
        _err(500, db_result.get("error", "Failed to delete document record from database"), "DATABASE_ERROR")


# ---------------------------------------------------------------------------
# QUERIES — Create / Read / Delete
# ---------------------------------------------------------------------------


@app.post(
    "/queries",
    tags=["Queries"],
    summary="Ask a question, get a RAG-generated answer (Create)",
    responses={
        502: {"model": ErrorResponse, "description": "DeepSeek API unreachable"},
        503: {"model": ErrorResponse, "description": "RAG system unavailable or index empty"},
        **_ERR_500,
    },
)
def create_query(body: QuestionRequest, rag_sys: RAGSystem = Depends(get_rag)):
    """
    Perform a semantic search over indexed chunks, build a structured context,
    call DeepSeek, and return the answer with source citations.

    Returns 200 even when no relevant documents are found — the `message` field
    explains the situation. Returns 5xx only for actual system failures.
    """
    # Fail fast if the index is empty so the client gets a clear error
    # instead of a generic "no results" message
    try:
        stats = rag_sys.chroma_manager.get_collection_stats()
        if stats.get("total_documents", 0) == 0:
            _err(
                503,
                "No documents are indexed yet. Upload PDFs via POST /documents first.",
                "INDEX_EMPTY",
            )
    except HTTPException:
        raise
    except Exception as exc:
        logger.warning("Could not verify index status before query: %s", exc)

    result = rag_sys.ask_question(body.question, use_cache=body.use_cache)

    # ask_question never raises — map success=False to appropriate HTTP errors
    if not result.get("success"):
        error_details = str(result.get("error_details", "")).lower()
        if any(kw in error_details for kw in ("connection", "timeout", "network")):
            _err(502, "Could not reach the DeepSeek API. Check connectivity and try again.", "LLM_UNAVAILABLE")
        _err(500, result.get("message", "Failed to process the query"), "QUERY_FAILED")

    return result


@app.get(
    "/queries/cache",
    response_model=CacheStatusResponse,
    tags=["Queries"],
    summary="Get query cache status (Read)",
    responses={**_ERR_503},
)
def get_cache_status(rag_sys: RAGSystem = Depends(get_rag)) -> CacheStatusResponse:
    """Return the number of cached responses and the cache configuration."""
    return CacheStatusResponse(
        cached_responses=len(rag_sys._query_cache),
        cache_ttl_seconds=int(rag_sys.config.get("cache_ttl", 300)),
        cache_enabled=bool(rag_sys.config.get("enable_cache", True)),
        timestamp=_ts(),
    )


@app.delete(
    "/queries/cache",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Queries"],
    summary="Clear the in-memory query cache (Delete)",
    responses={**_ERR_503},
)
def clear_cache(rag_sys: RAGSystem = Depends(get_rag)):
    """Flush all cached query responses. Subsequent identical questions will re-query ChromaDB."""
    rag_sys.clear_cache()


# ---------------------------------------------------------------------------
# SYSTEM — Read
# ---------------------------------------------------------------------------


@app.get("/health", tags=["System"], summary="Liveness probe")
def health_check():
    """Always returns 200. Use /system/status for a deep health check."""
    return {"status": "ok", "timestamp": _ts()}


@app.get(
    "/system/status",
    tags=["System"],
    summary="Full system status (Read)",
    responses={**_ERR_500, **_ERR_503},
)
def system_status(rag_sys: RAGSystem = Depends(get_rag)):
    """
    Return stats for: RAGSystem in-memory state, ChromaDB collection,
    SQLite book registry, and current configuration.
    """
    result = rag_sys.get_system_status()
    if not result.get("success"):
        _err(500, result.get("message", "Failed to retrieve system status"), "STATUS_ERROR")
    return result
