# RegistroConecta v2.0

Sistema RAG (Retrieval-Augmented Generation) para consultar documentos legales de SUNARP (Superintendencia Nacional de los Registros Públicos del Perú), refactorizado como arquitectura de microservicios. Procesa PDFs, almacena embeddings en ChromaDB y responde preguntas en español usando la API DeepSeek. El bot se llama **Regi**.

---

## Arquitectura de microservicios

```
                          ┌──────────────────────────────────────────────────────┐
                          │                   Cliente (HTTP)                      │
                          └────────────────────────┬─────────────────────────────┘
                                                   │
                                                   ▼
                          ┌──────────────────────────────────────────────────────┐
                          │           ms-gateway  :8000  (API Gateway)           │
                          │    Proxy transparente · enrutamiento · CORS          │
                          └──────┬───────────────┬───────────────┬───────────────┘
                                 │               │               │
               ┌─────────────────▼──┐   ┌────────▼────────┐  ┌──▼──────────────────┐
               │  ms-ingesta  :8001 │   │ ms-consulta:8002│  │ ms-metadatos  :8003 │
               │  Ingesta de PDFs   │   │ Consulta RAG    │  │ Metadatos docs      │
               │  ChromaDB · SQLite │   │ Caché · CB      │  │ ChromaDB · SQLite   │
               └────────┬───────────┘   └────────┬────────┘  └──────────┬──────────┘
                        │                        │                       │
                        └────────────────────────┼───────────────────────┘
                                                 │
                          ┌──────────────────────▼─────────────────────────────────┐
                          │         Almacenamiento compartido (./data/)            │
                          │    ChromaDB (vectores)  ·  SQLite (metadatos)          │
                          └────────────────────────────────────────────────────────┘

                          ┌──────────────────────────────────────────────────────┐
                          │       ms-estudiantes  :3000  (servicio aparte)        │
                          │       Node.js / Express  ←→  MongoDB  :27017          │
                          └──────────────────────────────────────────────────────┘
```

### Tabla de servicios

| Servicio | Puerto | Tecnología | Responsabilidad |
|---|---|---|---|
| `ms-gateway` | **8000** | FastAPI + httpx | Punto de entrada único: **sirve el frontend web** (single-origin), proxy transparente, enrutamiento y CORS |
| `ms-ingesta` | **8001** | FastAPI + pdfplumber + ChromaDB | Recibe PDFs, extrae chunks, genera embeddings y los almacena |
| `ms-consulta` | **8002** | FastAPI + RAGSystem + DeepSeek | Búsqueda semántica, generación de respuesta, caché y circuit breaker |
| `ms-metadatos` | **8003** | FastAPI + ChromaDB + SQLite | Expone metadatos de documentos indexados (libros, chunks, estadísticas) |
| `ms-estudiantes` | **3000** | Node.js + Express + Mongoose | API REST independiente para gestión de registros de estudiantes (MongoDB) |

---

## Puesta en marcha y apagado de los servicios

Esta es la forma en la que se levantaron y se cerraron los seis contenedores
(`ms-gateway`, `ms-ingesta`, `ms-consulta`, `ms-metadatos`, `ms-estudiantes` y `mongodb`)
durante el desarrollo. Todos los comandos se ejecutan desde la raíz del proyecto.

### Cómo se lanzaron los servicios

```bash
# 1. Construir las imágenes y arrancar todos los servicios en segundo plano (-d)
docker compose up --build -d

# 2. Verificar que los seis contenedores están "Up" (y healthy donde aplica)
docker compose ps
```

Al estar en segundo plano (`-d`), la terminal queda libre. El `docker-compose.override.yml`
se aplica automáticamente y activa el hot-reload (`uvicorn --reload` / `node --watch`),
por lo que los cambios en `src/` o en cada `ms-*/main.py` se recargan sin reconstruir.

Una vez arriba, el sistema queda disponible en:

| URL | Servicio |
|---|---|
| http://localhost:8000 | Frontend "Regi" + API (gateway) |
| http://localhost:8000/docs | Swagger UI del gateway |
| http://localhost:3000 | API de estudiantes (Node) |

> Si solo cambiaste código (no dependencias ni Dockerfile), no hace falta `--build`:
> basta `docker compose up -d`.

### Cómo cerrar los servicios correctamente

La forma **correcta y recomendada** de apagar el sistema es `docker compose down`: detiene
los contenedores de manera ordenada (envía SIGTERM, espera el cierre limpio) y elimina
contenedores y red, **preservando los volúmenes** (ChromaDB, SQLite y MongoDB no se pierden).

```bash
# Apagado correcto: detiene y elimina contenedores + red, CONSERVA los datos
docker compose down

# Confirmar que no queda ningún contenedor en marcha
docker compose ps
```

Variantes según lo que necesites:

```bash
# Pausar SIN eliminar (arranque más rápido luego con `docker compose start`)
docker compose stop

# Apagado total: elimina también los volúmenes → BORRA ChromaDB y MongoDB (irreversible)
docker compose down -v

# Detener un único servicio
docker compose stop ms-consulta
```

> ⚠️ **No cierres los servicios con `Ctrl+C` agresivo ni matando el proceso de Docker**:
> usa siempre `docker compose down` (o `stop`) para garantizar un cierre limpio y no dejar
> contenedores huérfanos ni la red `registroconecta-network` colgando. Reserva `down -v`
> únicamente cuando quieras partir de cero (re-indexar todos los PDFs desde vacío).

---

## Levantar con Docker Compose

### Desarrollo (hot-reload activo)

```bash
# Construye imágenes y levanta todos los servicios con recarga automática
docker compose up --build

# Solo reconstruir una imagen específica
docker compose up --build ms-gateway

# Ver logs en tiempo real de todos los servicios
docker compose logs -f

# Ver logs de un servicio específico
docker compose logs -f ms-consulta
```

El archivo `docker-compose.override.yml` se aplica automáticamente en desarrollo:
activa `uvicorn --reload` en los servicios Python y `node --watch` en el servicio Node.js,
montando el código fuente local directamente en los contenedores.

### Producción (sin hot-reload)

```bash
# Usa solo docker-compose.yml, ignora el override
docker compose -f docker-compose.yml up --build -d
```

### Comandos útiles

```bash
# Estado de todos los contenedores
docker compose ps

# Estadísticas de uso de memoria/CPU
docker stats --no-stream

# Detener y eliminar contenedores (preserva volúmenes)
docker compose down

# Detener, eliminar contenedores Y volúmenes (borra ChromaDB y MongoDB)
docker compose down -v

# Reiniciar un servicio tras cambios en src/
docker compose restart ms-metadatos
```

---

## Levantar servicios individuales para desarrollo local

Para desarrollar un microservicio sin Docker, activa el entorno virtual e instala dependencias:

```bash
# 1. Entorno virtual
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# 2. Dependencias
pip install -r requirements.txt
```

### ms-ingesta (puerto 8001)

```bash
cd ms-ingesta
uvicorn main:app --host 0.0.0.0 --port 8001 --reload --reload-dir . --reload-dir ../src
# Docs: http://localhost:8001/docs
```

### ms-consulta (puerto 8002)

```bash
cd ms-consulta
uvicorn main:app --host 0.0.0.0 --port 8002 --reload --reload-dir . --reload-dir ../src
# Docs: http://localhost:8002/docs
```

### ms-metadatos (puerto 8003)

```bash
cd ms-metadatos
uvicorn main:app --host 0.0.0.0 --port 8003 --reload --reload-dir . --reload-dir ../src
# Docs: http://localhost:8003/docs
```

### ms-gateway (puerto 8000)

```bash
# Requiere que los otros servicios estén corriendo; ajusta las URLs si usas localhost
MS_INGESTA_URL=http://localhost:8001 \
MS_CONSULTA_URL=http://localhost:8002 \
MS_METADATOS_URL=http://localhost:8003 \
uvicorn ms-gateway/main:app --host 0.0.0.0 --port 8000 --reload
# Docs: http://localhost:8000/docs
```

### ms-estudiantes (puerto 3000)

```bash
cd student-api
npm install
node --watch src/index.js    # requiere Node 20+
# API: http://localhost:3000
```

> **Nota:** Los servicios Python acceden a ChromaDB y SQLite en `data/chroma_db/` y los PDFs
> en `data/pdfs/`. Esos directorios se crean automáticamente al arrancar.

---

## Rutas expuestas por el gateway

Todas las llamadas al sistema pasan por **`http://localhost:8000`**.

| Método | Ruta | Destino | Descripción |
|---|---|---|---|
| `GET` | `/` | gateway | **Frontend web** (UI "Regi") servido por el gateway |
| `GET` | `/info` | gateway | Info de la arquitectura y rutas disponibles (JSON) |
| `GET` | `/health` | gateway | Health agregado de los 3 microservicios Python |
| `POST` | `/documents` | ms-ingesta | Subir y procesar un PDF (`field: pdf`) |
| `PUT` | `/documents/reprocess` | ms-ingesta | Reprocesar todos los PDFs de `data/pdfs/` |
| `POST` | `/query/ask` | ms-consulta | Consulta RAG — body: `{"question": "..."}` |
| `GET` | `/query/cache` | ms-consulta | Métricas de caché (ISO 25010 RNF1) |
| `DELETE` | `/query/cache` | ms-consulta | Limpiar caché de respuestas |
| `GET` | `/metadata/documents` | ms-metadatos | Listar documentos indexados |
| `GET` | `/metadata/documents/{id}` | ms-metadatos | Detalle de un documento por book_id |
| `GET` | `/metadata/stats` | ms-metadatos | Estadísticas de ChromaDB y SQLite |
| `GET` | `/docs` | gateway | Swagger UI interactivo |

---

## Acceso al frontend

El cliente web (la interfaz **"Regi"**) lo sirve el propio **ms-gateway**, de modo que
**UI y API comparten un único origen** (`http://localhost:8000`). No hay CORS entre el
navegador y la API ni URLs absolutas en el JavaScript: todas las llamadas son **relativas**.

```
Navegador ──► http://localhost:8000/        (un solo origen: UI + API)
   GET    /                    → frontend       (ms-gateway/static/index.html)
   GET    /metadata/stats      → dashboard      (ms-metadatos)
   POST   /query/ask           → chat RAG       (ms-consulta)
   POST   /documents           → subir PDF      (ms-ingesta)
   PUT    /documents/reprocess → reprocesar     (ms-ingesta)
   DELETE /query/cache         → limpiar caché  (ms-consulta)
```

> El monolito Flask (`app.py` + `templates/index.html`) queda como **referencia v1** y
> **ya no es la vía del frontend**. El microservicio Node `ms-estudiantes` (`:3000`) **no**
> pasa por el gateway; se consume directamente en `http://localhost:3000/api/students/...`.

---

## Tácticas ISO 25010 implementadas

### RNF1 — Performance Efficiency: Time Behaviour
**Caché de respuestas con métricas de hit rate** · implementado en `ms-consulta`

```
Pregunta del usuario
        │
        ▼
ms-consulta recibe POST /query/ask
        │
        ├── hash(question) presente en caché?
        │       │
        │   SÍ  └──► devuelve respuesta en < 1 ms  ─── HIT registrado
        │
        └── NO ──► pipeline RAG completo
                        ├── ChromaDB similarity search  (~50 ms)
                        └── DeepSeek API                (~5–25 s)
                               │
                               └──► guarda en caché (TTL 300 s) ─── MISS registrado
```

Métricas expuestas en `GET /query/cache`:

| Campo | Descripción |
|---|---|
| `hit_rate_pct` | % de consultas servidas desde caché |
| `avg_time_with_cache_s` | Tiempo promedio en un HIT |
| `avg_time_without_cache_s` | Tiempo promedio llamando al LLM |
| `speedup_factor` | Veces más rápido con caché vs sin caché |
| `total_time_saved_s` | Segundos acumulados ahorrados en la sesión |
| `cache_entries` | Entradas activas en caché |
| `cache_ttl_s` | TTL configurado (300 s) |

```bash
curl http://localhost:8000/query/cache
```

```json
{
  "iso25010_tactic": "Performance Efficiency — Time Behaviour (response caching)",
  "hits": 3,
  "misses": 1,
  "hit_rate_pct": 75.0,
  "avg_time_with_cache_s": 0.0003,
  "avg_time_without_cache_s": 22.3,
  "speedup_factor": 74333.0,
  "total_time_saved_s": 66.9,
  "cache_entries": 1,
  "cache_ttl_s": 300
}
```

---

### RNF2 — Reliability: Fault Tolerance
**Circuit Breaker para la API externa de DeepSeek** · implementado en `ms-consulta`

```
                    ┌─────────────┐
          inicio    │   CLOSED    │  operación normal — todas las llamadas pasan
       ───────────► │  (normal)   │
                    └──────┬──────┘
                           │  3 fallos consecutivos
                           ▼
                    ┌─────────────┐
        llamadas    │    OPEN     │  responde con fallback local (extrae líneas
        bloqueadas  │  (falla)    │  relevantes del contexto sin llamar a DeepSeek)
                    └──────┬──────┘
                           │  60 segundos transcurridos
                           ▼
                    ┌─────────────┐
        1 llamada   │  HALF_OPEN  │  prueba de recuperación
        de prueba   │  (prueba)   │
                    └──────┬──────┘
                    éxito  │  fallo
               ┌───────────┴───────────┐
               ▼                       ▼
           CLOSED                    OPEN
         (restaurado)           (reinicia timer de 60 s)
```

Estado expuesto en `GET /query/health`:

| Campo | Descripción |
|---|---|
| `state` | `CLOSED` / `OPEN` / `HALF_OPEN` |
| `consecutive_failures` | Fallos seguidos sin éxito |
| `failure_threshold` | Fallos necesarios para abrir (3) |
| `seconds_until_probe` | Segundos restantes para la llamada de prueba |
| `failure_rate_pct` | % de fallos sobre el total de llamadas |
| `rejected_calls` | Llamadas bloqueadas mientras el circuito estaba `OPEN` |

```bash
curl http://localhost:8000/query/health
```

```json
{
  "iso25010_tactic": "Reliability — Fault Tolerance (circuit breaker)",
  "state": "CLOSED",
  "consecutive_failures": 0,
  "failure_threshold": 3,
  "recovery_timeout_s": 60,
  "total_calls": 4,
  "total_successes": 4,
  "total_failures": 0,
  "rejected_calls": 0,
  "failure_rate_pct": 0.0
}
```

`GET /query/health` devuelve **HTTP 200** cuando el circuito está `CLOSED` o `HALF_OPEN`,
y **HTTP 503** cuando está `OPEN`.

---

## Variables de entorno

Crea un archivo `.env` en la raíz del proyecto (nunca lo subas al repositorio):

```env
# --- Requerido ---
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

# --- Opcionales (valores por defecto indicados) ---
FLASK_HOST=0.0.0.0
FLASK_PORT=5000
FLASK_ENV=development
```

> Docker Compose carga `.env` automáticamente en los servicios Python (`env_file: .env`).
> El servicio `ms-estudiantes` y `mongodb` no requieren variables adicionales; su URI de
> conexión se inyecta directamente desde `docker-compose.yml` (`MONGODB_URI`).

### Requisitos de memoria para Docker

Los servicios Python cargan `sentence-transformers` (modelo ~470 MB) y PyTorch en memoria.
Se recomienda asignar al menos **6–8 GB** a Docker Desktop:

`Docker Desktop → Settings → Resources → Memory`

Con el límite por defecto de ~4 GB el procesamiento de PDFs grandes puede provocar OOM.

---

## Estructura de carpetas

```
REGISTRO-CONECTA/
├── app.py                         # Servidor Flask monolítico (v1, referencia)
├── config.py                      # Parámetros globales compartidos por todos los MS
├── requirements.txt               # Dependencias Python (compartidas)
├── docker-compose.yml             # Orquestación producción
├── docker-compose.override.yml    # Hot-reload desarrollo (se aplica automático)
├── .env                           # Variables de entorno (NO commitear)
│
├── ms-gateway/                    # API Gateway — puerto 8000 (sirve también el frontend)
│   ├── Dockerfile
│   ├── main.py
│   └── static/
│       └── index.html             # Frontend web (UI Regi), servido en GET /
│
├── ms-ingesta/                    # Ingesta de documentos — puerto 8001
│   ├── Dockerfile
│   └── main.py
│
├── ms-consulta/                   # Consulta RAG — puerto 8002
│   ├── Dockerfile
│   └── main.py
│
├── ms-metadatos/                  # Metadatos de documentos — puerto 8003
│   ├── Dockerfile
│   └── main.py
│
├── src/                           # Núcleo compartido (montado como volumen en Docker)
│   ├── rag_system.py              # Orquestador RAG con caché y rescoring
│   ├── pdf_processor.py           # Extracción multi-estrategia (pdfplumber / PyPDF2)
│   ├── text_processor.py          # Chunking semántico por párrafos (50–140 palabras)
│   ├── chroma_manager.py          # CRUD ChromaDB + list_books() para metadatos
│   ├── embedding_service.py       # Singleton sentence-transformers (multilingual)
│   ├── database_manager.py        # Metadatos de PDFs procesados en SQLite
│   ├── deepseek_client.py         # Cliente DeepSeek API + CircuitBreaker
│   └── reset_chromadb.py          # Utilidad para limpiar el vector store
│
├── data/
│   ├── pdfs/                      # PDFs a indexar (persistido como volumen Docker)
│   └── chroma_db/                 # Vector store + SQLite (persistido como volumen Docker)
│
├── templates/
│   └── index.html                 # Frontend del monolito Flask v1 (referencia, no se usa)
│
├── tests/                         # Suite de tests unitarios e integración
│
└── student-api/                   # Servicio independiente Node.js/Express
    ├── Dockerfile
    ├── package.json
    └── src/
        ├── index.js
        ├── config/
        ├── models/
        ├── routes/
        └── middleware/
```

---

## Flujo de datos

### Ingesta de documentos

```
PDF subido via POST /documents (gateway)
        │
        ▼
ms-ingesta: guarda archivo en data/pdfs/
        │
        ▼
PDFProcessor.extract_text_with_structure()
   └── estrategia auto-seleccionada:
       pdfplumber_primary | pypdf2_primary | hybrid
        │
        ▼
TextProcessor: chunking por párrafos (50–140 palabras)
   └── elimina encabezados "Tribunal Registral" y pies de página
        │
        ▼
EmbeddingService: paraphrase-multilingual-MiniLM-L12-v2
        │
        ├──► ChromaManager → data/chroma_db/  (vectores + metadatos)
        └──► DatabaseManager → SQLite          (libro: páginas, chunks, calidad, tamaño, tiempo)
```

### Consulta RAG

```
POST /query/ask {"question": "..."} (gateway → ms-consulta)
        │
        ├── caché HIT?  ──► respuesta en < 1 ms
        │
        └── MISS
               │
               ▼
        ChromaManager.search_documents() — top_k=3
               │
               ▼
        RAGSystem: rescoring con términos legales
        (nulidad, mandato, inscripción, resolución…)
               │
               ▼
        DeepSeekClient (con CircuitBreaker)
               │
               └──► respuesta + citas de fuentes → caché → cliente
```

---

## Tests

```bash
# Activar entorno virtual primero
venv\Scripts\activate

# Suite completa
python -m unittest discover tests/

# Test individual
python -m unittest tests/test_complete_flow.py

# Reset ChromaDB (borra todos los documentos indexados)
python src/reset_chromadb.py
```
