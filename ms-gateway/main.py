# ms-gateway/main.py
import asyncio
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

import httpx
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("ms-gateway")

# ---------------------------------------------------------------------------
# Configuración — URLs de MSes desde variables de entorno
# ---------------------------------------------------------------------------

MS_INGESTA_URL   = os.getenv("MS_INGESTA_URL",   "http://ms-ingesta:8001")
MS_CONSULTA_URL  = os.getenv("MS_CONSULTA_URL",  "http://ms-consulta:8002")
MS_METADATOS_URL = os.getenv("MS_METADATOS_URL", "http://ms-metadatos:8003")

# Frontend estático servido por el propio gateway (single-origin: UI + API en :8000)
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")

# Headers hop-by-hop que nunca se reenvían
_HOP_BY_HOP = frozenset({
    "content-encoding", "content-length", "transfer-encoding",
    "connection", "keep-alive", "proxy-authenticate",
    "te", "trailers", "upgrade",
})

# ---------------------------------------------------------------------------
# Estado global
# ---------------------------------------------------------------------------

http_client: Optional[httpx.AsyncClient] = None

# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    global http_client
    logger.info("Inicializando ms-gateway...")
    http_client = httpx.AsyncClient(timeout=30.0)
    logger.info("ms-gateway listo — puerto 8000")
    yield
    await http_client.aclose()
    logger.info("ms-gateway detenido.")

# ---------------------------------------------------------------------------
# App + CORS
# ---------------------------------------------------------------------------

app = FastAPI(
    title="API Gateway — RegistroConecta",
    description="Punto de entrada único para los microservicios SUNARP",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Exception handler — formato {success, message, timestamp} en todos los errores
# ---------------------------------------------------------------------------

@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "message": exc.detail,
            "timestamp": datetime.now().isoformat(),
        },
    )

# ---------------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------------

async def _forward(request: Request, target_url: str, timeout: float = 30.0) -> Response:
    """
    Proxy transparente: reenvía método, headers, body y query params al MS.
    Filtra hop-by-hop headers en ambas direcciones.
    """
    headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in _HOP_BY_HOP and k.lower() != "host"
    }
    try:
        upstream = await http_client.request(
            method=request.method,
            url=target_url,
            headers=headers,
            content=await request.body(),
            params=dict(request.query_params),
            timeout=timeout,
        )
        resp_headers = {
            k: v for k, v in upstream.headers.items()
            if k.lower() not in _HOP_BY_HOP
        }
        return Response(
            content=upstream.content,
            status_code=upstream.status_code,
            headers=resp_headers,
            media_type=upstream.headers.get("content-type"),
        )
    except httpx.ConnectError as e:
        logger.error("MS no disponible: %s — %s", target_url, e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"Microservicio no disponible: {target_url}. "
                "Verifique que el servicio esté corriendo."
            ),
        )
    except httpx.TimeoutException as e:
        logger.error("Timeout contactando: %s — %s", target_url, e)
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=(
                f"Timeout al contactar: {target_url}. "
                "El servicio tardó demasiado en responder."
            ),
        )
    except httpx.RemoteProtocolError as e:
        logger.error("Protocolo roto con %s — %s", target_url, e)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                f"El microservicio {target_url} cerró la conexión inesperadamente. "
                "Puede estar reiniciándose — reintente en unos segundos."
            ),
        )
    except Exception as e:
        logger.error("Error de proxy hacia %s — %s: %s", target_url, type(e).__name__, e)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Error de gateway ({type(e).__name__}): {e or 'sin detalle'}",
        )


async def _check_health(url: str, name: str) -> dict:
    """Consulta el /health de un MS individual; siempre devuelve un dict, nunca lanza."""
    try:
        r = await http_client.get(url, timeout=5.0)
        body = r.json() if "application/json" in r.headers.get("content-type", "") else {}
        return {
            "name":        name,
            "status":      body.get("status", "unknown"),
            "http_status": r.status_code,
            "reachable":   True,
        }
    except httpx.ConnectError:
        return {"name": name, "status": "unreachable", "http_status": None, "reachable": False}
    except httpx.TimeoutException:
        return {"name": name, "status": "timeout",     "http_status": None, "reachable": False}
    except Exception as e:
        return {"name": name, "status": f"error: {e}", "http_status": None, "reachable": False}

# ---------------------------------------------------------------------------
# Routes — información y health del gateway
# ---------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
async def serve_ui():
    """Sirve el frontend (single-origin): la UI 'Regi' vive en el mismo origen que la API."""
    index = os.path.join(STATIC_DIR, "index.html")
    if not os.path.exists(index):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Frontend no encontrado: falta ms-gateway/static/index.html",
        )
    return FileResponse(index, media_type="text/html")


@app.get("/info", tags=["gateway"])
async def info():
    """Información general de la arquitectura (descubrimiento de microservicios)."""
    return {
        "service":     "API Gateway — RegistroConecta",
        "version":     "1.0.0",
        "description": "Punto de entrada único para los microservicios SUNARP",
        "microservices": {
            "ms-ingesta":   {"url": MS_INGESTA_URL,   "description": "Ingesta de documentos PDF"},
            "ms-consulta":  {"url": MS_CONSULTA_URL,  "description": "Consulta RAG + caché + circuit breaker"},
            "ms-metadatos": {"url": MS_METADATOS_URL, "description": "Metadatos de documentos indexados"},
        },
        "exposed_routes": {
            "POST   /documents":           "Subir y procesar un PDF          → ms-ingesta",
            "PUT    /documents/reprocess":  "Reprocesar todos los PDFs        → ms-ingesta",
            "POST   /query/ask":           "Consulta RAG con caché           → ms-consulta",
            "GET    /query/cache":         "Métricas del caché               → ms-consulta",
            "DELETE /query/cache":         "Limpiar caché                    → ms-consulta",
            "GET    /metadata/{path}":     "Pass-through                     → ms-metadatos",
            "GET    /health":              "Health agregado de los 3 MS",
        },
        "docs":      "http://localhost:8000/docs",
        "timestamp": datetime.now().isoformat(),
    }


@app.get("/health", tags=["gateway"])
async def aggregated_health():
    """
    Consulta el /health de los 3 MS en paralelo y agrega el resultado.
    Devuelve HTTP 200 si todos están up, HTTP 207 (Multi-Status) si alguno falla.
    """
    ms1, ms2, ms3 = await asyncio.gather(
        _check_health(f"{MS_INGESTA_URL}/ingest/health",     "ms-ingesta"),
        _check_health(f"{MS_CONSULTA_URL}/query/health",     "ms-consulta"),
        _check_health(f"{MS_METADATOS_URL}/metadata/health", "ms-metadatos"),
    )

    services = [ms1, ms2, ms3]
    all_up   = all(s["reachable"] for s in services)
    any_up   = any(s["reachable"] for s in services)
    overall  = "healthy" if all_up else ("degraded" if any_up else "down")

    return JSONResponse(
        status_code=200 if all_up else 207,
        content={
            "status":    overall,
            "gateway":   "ms-gateway",
            "services":  services,
            "timestamp": datetime.now().isoformat(),
        },
    )

# ---------------------------------------------------------------------------
# Routes — Ingesta de documentos → ms-ingesta (puerto 8001)
#
# Reescritura: /documents → /ingest/  (prefijo externo ≠ prefijo interno)
#   POST /documents           → POST /ingest/documents
#   PUT  /documents/reprocess → PUT  /ingest/reprocess
# ---------------------------------------------------------------------------

@app.post("/documents", tags=["ingesta"], summary="Subir y procesar un PDF")
async def upload_document(request: Request):
    return await _forward(request, f"{MS_INGESTA_URL}/ingest/documents", timeout=300.0)


@app.put("/documents/reprocess", tags=["ingesta"], summary="Reprocesar todos los PDFs")
async def reprocess_documents(request: Request):
    return await _forward(request, f"{MS_INGESTA_URL}/ingest/reprocess", timeout=300.0)


# ---------------------------------------------------------------------------
# Routes — Consulta RAG → ms-consulta (puerto 8002)
#
# Sin reescritura: prefijo externo /query == prefijo interno /query
# ---------------------------------------------------------------------------

@app.post("/query/ask", tags=["consulta"], summary="Consulta RAG con caché")
async def ask_question(request: Request):
    return await _forward(request, f"{MS_CONSULTA_URL}/query/ask")


@app.get("/query/cache", tags=["consulta"], summary="Métricas del caché")
async def cache_status(request: Request):
    return await _forward(request, f"{MS_CONSULTA_URL}/query/cache")


@app.delete("/query/cache", tags=["consulta"], summary="Limpiar caché de consultas")
async def clear_cache(request: Request):
    return await _forward(request, f"{MS_CONSULTA_URL}/query/cache")


# ---------------------------------------------------------------------------
# Routes — Metadatos → ms-metadatos (puerto 8003, catch-all)
#
# Pass-through completo: /metadata/{path} → /metadata/{path}
# Cuando MS3 esté creado, sus rutas pasan automáticamente sin tocar el gateway.
# ---------------------------------------------------------------------------

@app.api_route(
    "/metadata{path:path}",
    methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
    tags=["metadatos"],
    summary="Proxy a ms-metadatos (pass-through)",
)
async def proxy_metadatos(path: str, request: Request):
    return await _forward(request, f"{MS_METADATOS_URL}/metadata{path}")
