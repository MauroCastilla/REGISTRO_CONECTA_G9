# MS-Ingesta

Microservicio de ingesta de documentos SUNARP para RegistroConecta.
Procesa PDFs, genera embeddings con `paraphrase-multilingual-MiniLM-L12-v2`
y los indexa en ChromaDB.

**Puerto:** `8001`  
**Docs interactivos:** `http://localhost:8001/docs`

---

## Endpoints

### GET /ingest/health

Liveness probe — verifica que los tres componentes estén activos.

```bash
curl http://localhost:8001/ingest/health
```

**Respuesta (sistema sano):**
```json
{
  "status": "healthy",
  "service": "ms-ingesta",
  "timestamp": "2026-05-25T12:00:00",
  "components": {
    "pdf_processor": "active",
    "chroma_db": "active",
    "database": "active"
  }
}
```

**Respuesta (componente no disponible):**
```json
{
  "status": "degraded",
  "components": {
    "pdf_processor": "active",
    "chroma_db": "unavailable",
    "database": "active"
  }
}
```

---

### POST /ingest/documents

Sube un archivo PDF, lo procesa y lo indexa en ChromaDB.

```bash
curl -X POST http://localhost:8001/ingest/documents \
  -F "pdf=@/ruta/al/documento.pdf"
```

**Respuesta exitosa (HTTP 201):**
```json
{
  "success": true,
  "message": "PDF procesado correctamente: 47 chunks creados",
  "filename": "reglamento_sunarp.pdf",
  "chunks_processed": 47,
  "processing_time_seconds": 4.21,
  "timestamp": "2026-05-25T12:00:00"
}
```

**Errores posibles:**

| HTTP | Situación |
|------|-----------|
| 400  | El archivo no es un PDF |
| 422  | El PDF no tiene contenido extraíble o chunks válidos |
| 503  | Componentes no inicializados |
| 500  | Error interno del sistema |

```bash
# Error: archivo no es PDF
curl -X POST http://localhost:8001/ingest/documents \
  -F "pdf=@documento.docx"
# → HTTP 400: "El archivo debe ser un PDF (.pdf)"
```

---

### PUT /ingest/reprocess

Reprocesa **todos** los PDFs existentes en `data/pdfs/` e indexa en ChromaDB.
Útil para reconstruir el vector store tras cambios en la estrategia de chunking.

```bash
curl -X PUT http://localhost:8001/ingest/reprocess
```

**Respuesta exitosa:**
```json
{
  "success": true,
  "message": "Reprocesamiento completado: 5 OK, 0 errores",
  "total_pdfs": 5,
  "processed": 5,
  "failed": 0,
  "errors": [],
  "processing_time_seconds": 38.7,
  "timestamp": "2026-05-25T12:00:00"
}
```

**Respuesta con errores parciales:**
```json
{
  "success": false,
  "message": "Reprocesamiento completado: 4 OK, 1 errores",
  "total_pdfs": 5,
  "processed": 4,
  "failed": 1,
  "errors": [
    { "file": "corrupto.pdf", "error": "No se pudo extraer contenido de corrupto.pdf" }
  ],
  "processing_time_seconds": 31.2
}
```

**Directorio vacío:**
```json
{
  "success": true,
  "message": "No hay PDFs en el directorio",
  "total_pdfs": 0,
  "processed": 0,
  "failed": 0
}
```

---

## Ejecución local

```bash
# Desde la raíz del proyecto
cd ms-ingesta
uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

## Docker

```bash
# Build desde la raíz del proyecto (necesario para acceder a src/ y requirements.txt)
docker build -f ms-ingesta/Dockerfile -t ms-ingesta .
docker run -p 8001:8001 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/src:/app/src \
  --env-file .env \
  ms-ingesta
```

## Pipeline interno

```
PDF recibido
    │
    ▼
PDFProcessor.extract_text_with_structure(path, "adaptive")
    │   Estrategia seleccionada automáticamente:
    │   pdfplumber_primary / pypdf2_primary / hybrid
    │
    ▼
Filtro de calidad
    │   word_count ≥ 10  AND  len(text) ≥ 50 chars
    │
    ▼
ChromaManager.store_documents(chunks)
    │   EmbeddingService (paraphrase-multilingual-MiniLM-L12-v2)
    │   Almacenamiento en ChromaDB persistente
    │
    ▼
DatabaseManager.register_book(book_data)
    └── SQLite: books_metadata.db
```
