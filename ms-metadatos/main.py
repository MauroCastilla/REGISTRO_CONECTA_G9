# ms-metadatos/main.py
import sys
import os

# Permite importar desde la raíz del proyecto (src/, config.py)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from src.chroma_manager import ChromaManager
from src.database_manager import DatabaseManager
from config import Config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("ms-metadatos")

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
# Estado global
# ---------------------------------------------------------------------------

chroma_manager: Optional[ChromaManager] = None
db_manager: Optional[DatabaseManager] = None

# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    global chroma_manager, db_manager

    logger.info("Inicializando componentes de ms-metadatos...")
    os.makedirs(Config.CHROMA_DIR, exist_ok=True)

    chroma_manager = ChromaManager()
    db_manager     = DatabaseManager()

    logger.info("ms-metadatos listo — puerto 8003")
    yield
    logger.info("ms-metadatos detenido.")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="MS-Metadatos",
    description="Microservicio de consulta de metadatos de documentos SUNARP indexados",
    version="1.0.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# Exception handlers — formato {success, message, timestamp}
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
# Guard
# ---------------------------------------------------------------------------

def _require_components():
    if not (chroma_manager and db_manager):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Componentes no inicializados — intente más tarde.",
        )

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/metadata/health", response_model=HealthResponse, tags=["health"])
async def health():
    """Liveness probe — verifica ChromaDB y SQLite."""
    chroma_ok = False
    if chroma_manager:
        hc = chroma_manager.health_check()
        chroma_ok = hc.get("status") == "healthy"

    components = {
        "chroma_db": "active" if chroma_ok   else "unavailable",
        "database":  "active" if db_manager  else "unavailable",
    }
    all_ok = all(v == "active" for v in components.values())
    return HealthResponse(
        status="healthy" if all_ok else "degraded",
        service="ms-metadatos",
        timestamp=datetime.now().isoformat(),
        components=components,
    )


@app.get("/metadata/stats", tags=["metadatos"])
async def get_stats():
    """Estadísticas combinadas de SQLite (libros) y ChromaDB (chunks)."""
    _require_components()

    db_stats     = db_manager.get_book_stats()
    chroma_stats = chroma_manager.get_collection_stats()

    return {
        "success": True,
        "data": {
            "sqlite":   db_stats,
            "chroma_db": chroma_stats,
        },
        "timestamp": datetime.now().isoformat(),
    }


@app.get("/metadata/documents", tags=["metadatos"])
async def list_documents(
    limit: int = Query(50, ge=1, le=200, description="Máximo de documentos a retornar"),
):
    """Lista documentos indexados. Fuente primaria: SQLite. Fallback: ChromaDB."""
    _require_components()

    books = db_manager.get_books_list(limit=limit)
    source = "sqlite"

    if not books:
        chroma_books = chroma_manager.list_books()
        if chroma_books:
            books = chroma_books[:limit]
            source = "chroma_db"

    return {
        "success": True,
        "data": {
            "documents": books,
            "count":     len(books),
            "limit":     limit,
            "source":    source,
        },
        "timestamp": datetime.now().isoformat(),
    }


@app.get("/metadata/documents/{book_id}", tags=["metadatos"])
async def get_document(book_id: str):
    """Obtiene los metadatos completos de un documento por su book_id."""
    _require_components()

    detail = db_manager.get_book_detail(book_id)
    if "error" in detail:
        raise HTTPException(
            status_code=404,
            detail=f"Documento no encontrado: {book_id}",
        )

    return {
        "success": True,
        "data":    detail,
        "timestamp": datetime.now().isoformat(),
    }


@app.delete("/metadata/documents/{book_id}", tags=["metadatos"])
async def delete_document(book_id: str):
    """
    Elimina el registro de metadatos de un documento en SQLite.
    No elimina los chunks de ChromaDB — usar ms-ingesta/reprocess para sincronizar.
    """
    _require_components()

    detail = db_manager.get_book_detail(book_id)
    if "error" in detail:
        raise HTTPException(
            status_code=404,
            detail=f"Documento no encontrado: {book_id}",
        )

    result = db_manager.delete_book(book_id)
    if not result.get("success"):
        raise HTTPException(
            status_code=500,
            detail=f"Error eliminando documento: {result.get('error')}",
        )

    logger.info("Documento %s eliminado del registro de metadatos", book_id)
    return {
        "success": True,
        "message": f"Documento {book_id} eliminado del registro de metadatos",
        "book_id": book_id,
        "timestamp": datetime.now().isoformat(),
    }
