# MS-Metadatos

Microservicio de consulta de metadatos de documentos SUNARP indexados.
Expone los registros de SQLite (`books_metadata.db`) y las estadísticas de ChromaDB
en modo lectura. No procesa ni indexa documentos.

**Puerto:** `8003`  
**Docs interactivos:** `http://localhost:8003/docs`

---

## Endpoints

### GET /metadata/health

Liveness probe — verifica ChromaDB y SQLite.

```bash
curl http://localhost:8003/metadata/health
```

**Respuesta:**
```json
{
  "status": "healthy",
  "service": "ms-metadatos",
  "timestamp": "2026-05-25T12:00:00",
  "components": {
    "chroma_db": "active",
    "database": "active"
  }
}
```

---

### GET /metadata/stats

Estadísticas combinadas de SQLite (libros procesados) y ChromaDB (chunks indexados).

```bash
curl http://localhost:8003/metadata/stats
```

**Respuesta:**
```json
{
  "success": true,
  "data": {
    "sqlite": {
      "total_books": 5,
      "total_chunks": 312,
      "total_pages": 148,
      "avg_quality_score": 0.76,
      "total_storage_mb": 14.3
    },
    "chroma_db": {
      "total_documents": 312,
      "unique_books": 5,
      "books_list": ["reglamento_sunarp.pdf", "ley_29090.pdf"],
      "chunk_types": ["paragraph", "header"],
      "status": "active",
      "collection_name": "sunarp_documents"
    }
  },
  "timestamp": "2026-05-25T12:00:00"
}
```

---

### GET /metadata/documents

Lista todos los documentos indexados. Soporta paginación con `?limit=`.

```bash
# Últimos 50 (por defecto)
curl http://localhost:8003/metadata/documents

# Últimos 10
curl "http://localhost:8003/metadata/documents?limit=10"

# Máximo 200
curl "http://localhost:8003/metadata/documents?limit=200"
```

**Respuesta:**
```json
{
  "success": true,
  "data": {
    "documents": [
      {
        "book_id": "a3f8c12d9e01",
        "book_name": "reglamento_sunarp.pdf",
        "total_pages": 48,
        "total_chunks": 87,
        "processed_date": "2026-05-25T10:30:00",
        "quality_score": 0.82
      }
    ],
    "count": 1,
    "limit": 50
  },
  "timestamp": "2026-05-25T12:00:00"
}
```

---

### GET /metadata/documents/{book_id}

Obtiene los metadatos completos de un documento por su `book_id`.

```bash
curl http://localhost:8003/metadata/documents/a3f8c12d9e01
```

**Respuesta:**
```json
{
  "success": true,
  "data": {
    "book_id": "a3f8c12d9e01",
    "book_name": "reglamento_sunarp.pdf",
    "file_path": "/app/data/pdfs/reglamento_sunarp.pdf",
    "total_pages": 48,
    "total_chunks": 87,
    "file_size_mb": 3.2,
    "processing_time": 4.71,
    "quality_score": 0.82,
    "processed_date": "2026-05-25T10:30:00",
    "status": "processed"
  },
  "timestamp": "2026-05-25T12:00:00"
}
```

**Error (no encontrado):**
```json
{
  "success": false,
  "message": "Documento no encontrado: a3f8c12d9e01",
  "timestamp": "2026-05-25T12:00:00"
}
```

---

### DELETE /metadata/documents/{book_id}

Elimina el registro de metadatos en SQLite. **No elimina los chunks de ChromaDB.**
Para sincronizar ambas fuentes usa `PUT /ingest/reprocess` en ms-ingesta.

```bash
curl -X DELETE http://localhost:8003/metadata/documents/a3f8c12d9e01
```

**Respuesta:**
```json
{
  "success": true,
  "message": "Documento a3f8c12d9e01 eliminado del registro de metadatos",
  "book_id": "a3f8c12d9e01",
  "timestamp": "2026-05-25T12:00:00"
}
```

---

## Ejecución local

```bash
# Desde la raíz del proyecto
cd ms-metadatos
uvicorn main:app --host 0.0.0.0 --port 8003 --reload
```

## Docker

```bash
# Build desde la raíz del proyecto
docker build -f ms-metadatos/Dockerfile -t ms-metadatos .
docker run -p 8003:8003 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/src:/app/src \
  --env-file .env \
  ms-metadatos
```

## Fuentes de datos

| Fuente | Qué almacena | Métodos usados |
|--------|-------------|----------------|
| SQLite `books_metadata.db` | Registro de PDFs procesados (nombre, páginas, chunks, calidad) | `get_books_list`, `get_book_detail`, `get_book_stats`, `delete_book` |
| ChromaDB `sunarp_documents` | Chunks de texto con embeddings | `get_collection_stats`, `health_check` |
