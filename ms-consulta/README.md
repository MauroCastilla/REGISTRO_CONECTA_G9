# MS-Consulta

Microservicio de consulta RAG para RegistroConecta. Recibe preguntas en lenguaje natural,
recupera contexto de ChromaDB y genera respuestas con DeepSeek LLM.

**Puerto:** `8002`  
**Docs interactivos:** `http://localhost:8002/docs`

---

## Endpoints

### GET /query/health

Liveness probe. Incluye el estado completo del circuit breaker de DeepSeek.

```bash
curl http://localhost:8002/query/health
```

**Respuesta (sistema sano):**
```json
{
  "status": "healthy",
  "service": "ms-consulta",
  "timestamp": "2026-05-25T12:00:00",
  "components": {
    "rag_system": "active",
    "deepseek_api": "available"
  },
  "circuit_breaker": {
    "iso25010_tactic": "Reliability — Fault Tolerance (circuit breaker)",
    "state": "CLOSED",
    "consecutive_failures": 0,
    "failure_threshold": 3,
    "recovery_timeout_s": 60,
    "total_calls": 42,
    "total_successes": 41,
    "total_failures": 1,
    "failure_rate_pct": 2.4
  }
}
```

**Respuesta (circuito abierto):**
```json
{
  "status": "degraded",
  "components": { "deepseek_api": "circuit_open" },
  "circuit_breaker": {
    "state": "OPEN",
    "seconds_open": 18.3,
    "seconds_until_probe": 41.7
  }
}
```

---

### POST /query/ask

Procesa una pregunta contra el corpus SUNARP. Soporta caché opcional.

```bash
curl -X POST http://localhost:8002/query/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Cuáles son los requisitos para inscribir una hipoteca?"}'
```

**Con caché desactivado:**
```bash
curl -X POST http://localhost:8002/query/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Qué es la nulidad registral?", "use_cache": false}'
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Según el artículo 48 del Reglamento General de los Registros Públicos...",
  "bot": "Regi",
  "sources": [
    {
      "book": "reglamento_general.pdf",
      "page": 23,
      "similarity": "0.872",
      "relevance": "0.941"
    }
  ],
  "results_count": 3,
  "processing_time": 1.24,
  "from_cache": false,
  "context_quality": 0.871,
  "timestamp": "2026-05-25T12:00:00"
}
```

**Respuesta desde caché** (`from_cache: true`, tiempo < 0.01 s):
```json
{
  "success": true,
  "message": "Según el artículo 48...",
  "from_cache": true,
  "processing_time": 0.0003
}
```

---

### GET /query/cache

Estado del caché en memoria: hit rate, speedup factor y tiempo ahorrado acumulado.

```bash
curl http://localhost:8002/query/cache
```

**Respuesta:**
```json
{
  "success": true,
  "data": {
    "iso25010_tactic": "Performance Efficiency — Time Behaviour (response caching)",
    "hits": 38,
    "misses": 12,
    "total_requests": 50,
    "hit_rate_pct": 76.0,
    "avg_time_with_cache_s": 0.0004,
    "avg_time_without_cache_s": 2.31,
    "speedup_factor": 5775.0,
    "total_time_saved_s": 84.7,
    "cache_entries": 12,
    "cache_ttl_s": 300,
    "cache_enabled": true
  },
  "timestamp": "2026-05-25T12:00:00"
}
```

---

### DELETE /query/cache

Invalida todas las entradas del caché. Las métricas acumuladas (hits, misses, tiempo ahorrado) se conservan.

```bash
curl -X DELETE http://localhost:8002/query/cache
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Caché limpiado: 12 entradas eliminadas",
  "timestamp": "2026-05-25T12:00:00"
}
```

---

## Tácticas ISO 25010 implementadas

### RNF1 — Performance Efficiency: Time Behaviour (caché)

**Táctica:** Response Caching  
**Clase ISO 25010:** Performance Efficiency → Time Behaviour

El decorador `@cached_query` en `RAGSystem` intercepta cada llamada a `ask_question`:

- **HIT:** devuelve la respuesta almacenada en < 1 ms. No hay llamada a ChromaDB ni a DeepSeek.
- **MISS:** ejecuta el pipeline completo (~1-3 s), cachea el resultado con TTL de 300 s.

Las métricas se exponen en `GET /query/cache`:

| Métrica | Significado |
|---|---|
| `hit_rate_pct` | % de consultas servidas desde caché |
| `speedup_factor` | Cuántas veces más rápido con caché vs. sin caché |
| `total_time_saved_s` | Segundos de cómputo ahorrados en total |

---

### RNF2 — Reliability: Fault Tolerance (circuit breaker)

**Táctica:** Circuit Breaker  
**Clase ISO 25010:** Reliability → Fault Tolerance

`DeepSeekClient` envuelve cada llamada HTTP a la API de DeepSeek con un `CircuitBreaker`:

| Estado | Significado | Comportamiento |
|---|---|---|
| `CLOSED` | Normal | Todas las llamadas pasan |
| `OPEN` | Fallo detectado | Llamadas rechazadas; respuesta de fallback inmediata |
| `HALF_OPEN` | Recuperación | Una llamada de prueba; si falla → OPEN, si ok → CLOSED |

**Transiciones:**
- `CLOSED` → `OPEN`: 3 fallos consecutivos
- `OPEN` → `HALF_OPEN`: transcurridos 60 s
- `HALF_OPEN` → `CLOSED`: llamada de prueba exitosa

El estado completo se expone en `GET /query/health` → campo `circuit_breaker`.

---

## Ejecución local

```bash
# Desde la raíz del proyecto
cd ms-consulta
uvicorn main:app --host 0.0.0.0 --port 8002 --reload
```

## Docker

```bash
# Desde la raíz del proyecto
docker build -f ms-consulta/Dockerfile -t ms-consulta .
docker run -p 8002:8002 --env-file .env ms-consulta
```
