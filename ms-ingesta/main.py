# ms-ingesta/main.py
import sys
import os

# Permite importar desde la raíz del proyecto (src/, config.py)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import hashlib
import re
import shutil
import time
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from src.pdf_processor import PDFProcessor
from src.chroma_manager import ChromaManager       # EmbeddingService vive dentro de ChromaManager
from src.database_manager import DatabaseManager
from config import Config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("ms-ingesta")

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class ErrorResponse(BaseModel):
    success: bool = False
    message: str
    timestamp: str

class HealthResponse(BaseModel):
    status: str
    service: str
    timestamp: str
    components: dict

# ---------------------------------------------------------------------------
# Estado global de componentes
# ---------------------------------------------------------------------------

pdf_processor: Optional[PDFProcessor] = None
chroma_manager: Optional[ChromaManager] = None
db_manager: Optional[DatabaseManager] = None

# ---------------------------------------------------------------------------
# Lifespan — inicializa y libera componentes
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    global pdf_processor, chroma_manager, db_manager

    logger.info("Inicializando componentes de ms-ingesta...")
    os.makedirs(Config.PDFS_DIR, exist_ok=True)
    os.makedirs(Config.CHROMA_DIR, exist_ok=True)

    pdf_processor  = PDFProcessor()
    chroma_manager = ChromaManager()
    db_manager     = DatabaseManager()

    logger.info("ms-ingesta listo — puerto 8001")
    yield
    logger.info("ms-ingesta detenido.")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="MS-Ingesta",
    description="Microservicio de ingesta de documentos SUNARP",
    version="1.0.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# Exception handlers — formato consistente {success, message, timestamp}
# ---------------------------------------------------------------------------

@app.exception_handler(HTTPException)
async def http_error_handler(request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            message=exc.detail,
            timestamp=datetime.now().isoformat(),
        ).model_dump(),
    )

@app.exception_handler(RequestValidationError)
async def validation_error_handler(request, exc: RequestValidationError):
    first = exc.errors()[0]
    msg = f"{first['loc'][-1]}: {first['msg']}"
    return JSONResponse(
        status_code=422,
        content=ErrorResponse(
            message=msg,
            timestamp=datetime.now().isoformat(),
        ).model_dump(),
    )

# ---------------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------------

def _safe_filename(raw: str) -> str:
    """Sanitiza nombre de archivo: solo letras, números, puntos y guiones."""
    name = os.path.basename(raw)
    return re.sub(r"[^\w.\-]", "_", name)

def _book_id(filename: str) -> str:
    return hashlib.md5(filename.encode()).hexdigest()[:12]

def _require_components():
    if not (pdf_processor and chroma_manager and db_manager):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Componentes no inicializados — intente más tarde.",
        )

def _process_single_pdf(file_path: str, filename: str) -> dict:
    """Extrae → filtra chunks de calidad → indexa en ChromaDB → registra en SQLite."""
    t0 = time.perf_counter()
    chunks = pdf_processor.extract_text_with_structure(file_path, "adaptive")
    if not chunks:
        raise ValueError(f"No se pudo extraer contenido de {filename}")

    valid = [
        c for c in chunks
        if c.get("word_count", 0) >= 10 and len(c.get("text", "").strip()) >= 50
    ]
    if not valid:
        raise ValueError(f"No se encontraron chunks válidos en {filename}")

    chroma_manager.store_documents(valid)

    # Métricas del libro para SQLite.
    #   - total_pages: páginas distintas (mismo criterio que processing_pipeline.py:43)
    #   - chunk_quality_score: promedio real de la calidad de los chunks indexados
    #   - file_size_mb / processing_time_seconds: trazabilidad del procesamiento
    pages = {c.get("page") for c in valid if c.get("page") not in (None, "N/A")}
    avg_quality = sum(c.get("quality_score", 0.5) for c in valid) / len(valid)
    file_size_mb = round(os.path.getsize(file_path) / (1024 * 1024), 2)
    elapsed = round(time.perf_counter() - t0, 2)

    book_data = {
        "book_id":                 _book_id(filename),
        "book_name":               filename,
        "file_path":               file_path,
        "total_pages":             len(pages),
        "total_chunks":            len(valid),
        "file_size_mb":            file_size_mb,
        "processing_time_seconds": elapsed,
        "chunk_quality_score":     round(avg_quality, 3),
        "status":                  "processed",
    }
    try:
        db_manager.register_book(book_data)
    except Exception as e:
        logger.warning("DB register error para %s (no fatal): %s", filename, e)

    return {"chunks": len(valid), "book_data": book_data}

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/ingest/health", response_model=HealthResponse, tags=["health"])
async def health():
    """Liveness probe — verifica estado de los componentes."""
    components = {
        "pdf_processor": "active" if pdf_processor else "unavailable",
        "chroma_db":     "active" if chroma_manager else "unavailable",
        "database":      "active" if db_manager     else "unavailable",
    }
    all_ok = all(v == "active" for v in components.values())
    return HealthResponse(
        status="healthy" if all_ok else "degraded",
        service="ms-ingesta",
        timestamp=datetime.now().isoformat(),
        components=components,
    )


@app.post("/ingest/documents", status_code=status.HTTP_201_CREATED, tags=["ingesta"])
async def ingest_document(pdf: UploadFile = File(..., description="Archivo PDF a procesar")):
    """Sube un PDF, extrae chunks, los indexa en ChromaDB y registra en SQLite."""
    _require_components()

    if not pdf.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="El archivo debe ser un PDF (.pdf)")

    filename  = _safe_filename(pdf.filename)
    file_path = os.path.join(Config.PDFS_DIR, filename)

    t0 = time.perf_counter()
    try:
        with open(file_path, "wb") as f:
            shutil.copyfileobj(pdf.file, f)

        result  = _process_single_pdf(file_path, filename)
        elapsed = round(time.perf_counter() - t0, 2)

        logger.info("Ingested %s: %d chunks en %ss", filename, result["chunks"], elapsed)
        return {
            "success":                 True,
            "message":                 f"PDF procesado correctamente: {result['chunks']} chunks creados",
            "filename":                filename,
            "chunks_processed":        result["chunks"],
            "processing_time_seconds": elapsed,
            "timestamp":               datetime.now().isoformat(),
        }

    except ValueError as e:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(status_code=422, detail=str(e))

    except Exception as e:
        if os.path.exists(file_path):
            os.remove(file_path)
        logger.error("Error ingesting %s: %s", filename, e)
        raise HTTPException(status_code=500, detail=f"Error procesando PDF: {e}")


@app.put("/ingest/reprocess", tags=["ingesta"])
async def reprocess_all():
    """Reprocesa todos los PDFs del directorio data/pdfs/ e indexa en ChromaDB."""
    _require_components()

    if not os.path.exists(Config.PDFS_DIR):
        raise HTTPException(status_code=404, detail="Directorio de PDFs no encontrado")

    pdf_files = [f for f in os.listdir(Config.PDFS_DIR) if f.lower().endswith(".pdf")]

    if not pdf_files:
        return {
            "success":                 True,
            "message":                 "No hay PDFs en el directorio",
            "total_pdfs":              0,
            "processed":               0,
            "failed":                  0,
            "errors":                  [],
            "processing_time_seconds": 0.0,
            "timestamp":               datetime.now().isoformat(),
        }

    t0 = time.perf_counter()
    processed, failed, errors = 0, 0, []

    for filename in pdf_files:
        file_path = os.path.join(Config.PDFS_DIR, filename)
        try:
            _process_single_pdf(file_path, filename)
            processed += 1
            logger.info("Reprocessed: %s", filename)
        except Exception as e:
            failed += 1
            errors.append({"file": filename, "error": str(e)})
            logger.error("Error reprocessing %s: %s", filename, e)

    elapsed = round(time.perf_counter() - t0, 2)
    return {
        "success":                 failed == 0,
        "message":                 f"Reprocesamiento completado: {processed} OK, {failed} errores",
        "total_pdfs":              len(pdf_files),
        "processed":               processed,
        "failed":                  failed,
        "errors":                  errors,
        "processing_time_seconds": elapsed,
        "timestamp":               datetime.now().isoformat(),
    }
