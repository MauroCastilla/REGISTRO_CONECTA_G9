# ms-consulta/main.py
import sys
import os

# Permite importar desde la raíz del proyecto (src/, config.py)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from src.rag_system import RAGSystem

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("ms-consulta")

# ---------------------------------------------------------------------------
# Pydantic models
# ---------------------------------------------------------------------------

class QuestionRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000, description="Pregunta en lenguaje natural")
    use_cache: bool = Field(True, description="Usar caché de respuestas")

class ErrorResponse(BaseModel):
    success: bool = False
    message: str
    timestamp: str

class HealthResponse(BaseModel):
    status: str
    service: str
    timestamp: str
    components: dict
    circuit_breaker: dict

# ---------------------------------------------------------------------------
# Estado global
# ---------------------------------------------------------------------------

rag_system: Optional[RAGSystem] = None

# ---------------------------------------------------------------------------
# Lifespan — inicializa RAGSystem al arrancar
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    global rag_system
    logger.info("Inicializando ms-consulta...")
    rag_system = RAGSystem({
        "processing_mode": "balanced",
        "enable_cache": True,
        "max_workers": 2,
    })
    logger.info("ms-consulta listo — puerto 8002")
    yield
    logger.info("ms-consulta detenido.")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(
    title="MS-Consulta",
    description="Microservicio de consulta RAG — caché + circuit breaker (ISO 25010)",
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
# Guard
# ---------------------------------------------------------------------------

def _require_rag():
    if not rag_system:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="RAGSystem no inicializado — intente más tarde.",
        )

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/query/health", response_model=HealthResponse, tags=["health"])
async def health():
    """
    Liveness probe. Expone circuit_breaker.get_status() completo.
    ISO 25010: Reliability — Fault Tolerance.
    """
    cb_status = {}
    deepseek_state = "unknown"

    if rag_system and hasattr(rag_system, "deepseek_client"):
        cb_status = rag_system.deepseek_client.circuit_breaker.get_status()
        deepseek_state = cb_status.get("state", "unknown")

    components = {
        "rag_system": "active" if rag_system else "unavailable",
        "deepseek_api": (
            "available"    if deepseek_state == "CLOSED"    else
            "probing"      if deepseek_state == "HALF_OPEN" else
            "circuit_open" if deepseek_state == "OPEN"      else
            "unknown"
        ),
    }

    overall = (
        "degraded" if deepseek_state == "OPEN" else
        "starting" if not rag_system          else
        "healthy"
    )

    return HealthResponse(
        status=overall,
        service="ms-consulta",
        timestamp=datetime.now().isoformat(),
        components=components,
        circuit_breaker=cb_status,
    )


@app.post("/query/ask", tags=["consulta"])
async def ask(body: QuestionRequest):
    """
    Procesa una pregunta contra el corpus SUNARP.

    - Caché en memoria con TTL 300 s (ISO 25010: Performance Efficiency).
    - DeepSeek protegido por circuit breaker (ISO 25010: Reliability).
    - Devuelve las fuentes recuperadas y métricas de la consulta.
    """
    _require_rag()
    # ask_question gestiona caché vía @cached_query y circuit breaker internamente
    return rag_system.ask_question(body.question, use_cache=body.use_cache)


@app.get("/query/cache", tags=["caché"])
async def cache_status():
    """
    Métricas del caché: hit_rate, speedup_factor, tiempo total ahorrado.
    ISO 25010: Performance Efficiency — Time Behaviour.
    """
    _require_rag()
    return {
        "success": True,
        "data": rag_system.get_cache_metrics(),
        "timestamp": datetime.now().isoformat(),
    }


@app.delete("/query/cache", tags=["caché"])
async def clear_cache():
    """Invalida todas las entradas del caché. Las métricas acumuladas se conservan."""
    _require_rag()
    entries_before = rag_system.get_cache_metrics().get("cache_entries", 0)
    rag_system.clear_cache()
    return {
        "success": True,
        "message": f"Caché limpiado: {entries_before} entradas eliminadas",
        "timestamp": datetime.now().isoformat(),
    }
