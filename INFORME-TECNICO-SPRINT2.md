# Informe Técnico — RegistroConecta (Sprint 2)

> **Documento base para el informe en Google Documents.** Cada sección está numerada según la
> rúbrica de *Presentación del Proyecto (Sprints)*, puntos **1 al 13**. Los diagramas están en
> **Mermaid**: péguelos en [mermaid.live](https://mermaid.live) o en una extensión de
> Google Docs/Markdown para exportarlos como imagen y luego incrustarlos en el informe.
> Los bloques `📷 CAPTURA` indican dónde insertar una captura de pantalla del sistema real.

---

## 1. Portada

| Campo | Contenido |
|---|---|
| **Proyecto** | RegistroConecta — Asistente RAG para consultas registrales SUNARP |
| **Nombre corto** | RegistroConecta (bot: *Regi*) |
| **Equipo Nº** | _<completar>_ |
| **Curso** | Ingeniería de Software / Proyecto — FISI · EP Ingeniería de Sistemas (UNMSM) |
| **Video explicativo (4'–7')** | _<vincular URL, verificar acceso para docente y mentor>_ |

### Integrantes

| Foto | Nombre corto | Rol |
|---|---|---|
| 📷 _foto_ | _<nombre>_ | Líder / Product Owner |
| 📷 _foto_ | _<nombre>_ | Backend / RAG |
| 📷 _foto_ | _<nombre>_ | Datos / DevSecOps |
| 📷 _foto_ | _<nombre>_ | Frontend / QA |

---

## 2. Tabla de contenido

1. [Portada](#1-portada)
2. [Tabla de contenido](#2-tabla-de-contenido)
3. [Reto o problema abordado (ODS)](#3-reto-o-problema-abordado-ods)
4. [Modelo de negocio (Lean Canvas) y propuesta de solución](#4-modelo-de-negocio-lean-canvas-y-propuesta-de-solución)
5. [Mapa de procesos del negocio](#5-mapa-de-procesos-del-negocio)
6. [Modelo de datos transaccional — OLTP](#6-modelo-de-datos-transaccional--oltp)
7. [Arquitectura de la aplicación (C4 / UML)](#7-arquitectura-de-la-aplicación-c4--uml)
8. [CRUD y funciones de agregación](#8-crud-y-funciones-de-agregación)
9. [Cliente Web](#9-cliente-web)
10. [Transacción relevante y reglas de negocio](#10-transacción-relevante-y-reglas-de-negocio)
11. [Adopción de DevSecOps](#11-adopción-de-devsecops)
12. [Plataforma en la nube](#12-plataforma-en-la-nube)
13. [Validación de la solución (MVP) con early adopters](#13-validación-de-la-solución-mvp-con-early-adopters)
- [Anexo: mapeo rúbrica → artefactos](#anexo-mapeo-rúbrica--artefactos)

---

## 3. Reto o problema abordado (ODS)

### Problema

Las normas registrales de la **SUNARP** (precedentes del Tribunal Registral, acuerdos plenarios,
resoluciones) están dispersas en cientos de páginas de PDFs densos y técnicos. Un ciudadano,
estudiante o registrador que necesita resolver una duda concreta —por ejemplo *"¿procede la
inscripción cuando existe un mandato judicial de nulidad?"*— debe leer documentos extensos sin
una herramienta que responda en lenguaje natural **citando la fuente exacta**.

### Solución en una frase

> Un asistente conversacional (RAG) que responde preguntas en español sobre normativa registral
> SUNARP, **fundamentando cada respuesta con citas** del documento oficial, sin inventar contenido.

### Alineamiento con los ODS

| ODS | Cómo contribuye RegistroConecta |
|---|---|
| **ODS 16** — Paz, Justicia e Instituciones Sólidas | Democratiza el acceso a la información jurídico-registral y aumenta la transparencia de las instituciones públicas. |
| **ODS 4** — Educación de Calidad | Sirve como herramienta de estudio para estudiantes de Derecho e Ingeniería sobre normativa registral. |
| **ODS 9** — Industria, Innovación e Infraestructura | Aplica IA (RAG + embeddings multilingües) sobre infraestructura pública de datos abiertos. |

📷 **CAPTURA:** logo SUNARP + captura de un PDF de acuerdos plenarios como evidencia del corpus.

---

## 4. Modelo de negocio (Lean Canvas) y propuesta de solución

```mermaid
graph TB
    subgraph LC["LEAN CANVAS — RegistroConecta"]
        P["PROBLEMA<br/>• Normativa SUNARP dispersa en PDFs<br/>• Búsqueda manual lenta<br/>• Respuestas sin fuente verificable"]
        S["SOLUCIÓN<br/>• RAG con citas obligatorias<br/>• Búsqueda semántica multilingüe<br/>• Respuesta en lenguaje natural"]
        UVP["PROPUESTA DE VALOR ÚNICA<br/>Respuestas confiables y citadas<br/>en segundos, sin alucinaciones"]
        VA["VENTAJA ESPECIAL<br/>• Corpus curado SUNARP<br/>• Rescoring por términos legales<br/>• 100% en español"]
        CS["SEGMENTOS DE CLIENTE<br/>• Estudiantes de Derecho<br/>• Registradores / asistentes<br/>• Ciudadanos con trámites"]
        KM["MÉTRICAS CLAVE<br/>• Hit rate de caché<br/>• Preguntas resueltas/día<br/>• % respuestas con cita"]
        CH["CANALES<br/>• Web app<br/>• API (gateway)"]
        CST["ESTRUCTURA DE COSTOS<br/>• API DeepSeek (tokens)<br/>• Cómputo/embeddings<br/>• Hosting nube"]
        RS["FUENTES DE INGRESO<br/>• Freemium institucional<br/>• Licencia B2B estudios"]
    end
    P --- S --- UVP --- VA --- CS
    KM --- CH --- CST --- RS
```

### Diferencial frente a soluciones existentes

| Solución | Limitación | Diferencial de RegistroConecta |
|---|---|---|
| Buscador del portal SUNARP | Búsqueda por palabra clave exacta, sin lenguaje natural | Búsqueda **semántica** + respuesta redactada |
| ChatGPT / LLM genérico | Alucina, no conoce el corpus oficial, sin citas | Responde **solo** desde el corpus indexado y **cita la fuente** |
| Lectura manual del PDF | Lenta, requiere experticia | Respuesta en segundos con la cita exacta |

---

## 5. Mapa de procesos del negocio

### Mapa de procesos (nivel 0)

```mermaid
graph LR
    subgraph EST["Procesos estratégicos"]
        E1[Gobierno del dato]
        E2[Gestión de calidad de respuestas]
    end
    subgraph CORE["Procesos clave (cadena de valor)"]
        C1[Ingesta de<br/>documentos]
        C2[Indexación<br/>semántica]
        C3[Consulta RAG<br/>del usuario]
        C4[Entrega de<br/>respuesta + citas]
        C1 --> C2 --> C3 --> C4
    end
    subgraph SUP["Procesos de soporte"]
        S1[DevSecOps / CI-CD]
        S2[Operación en la nube]
        S3[Gestión de metadatos]
    end
    EST -.gobierna.-> CORE
    SUP -.habilita.-> CORE
```

### Proceso a automatizar: **Consulta registral asistida** (BPMN simplificado)

```mermaid
flowchart TD
    A([Usuario tiene una duda registral]) --> B[Escribe la pregunta en la web]
    B --> C{¿Respuesta en caché?}
    C -- Sí --> D[Devuelve respuesta cacheada < 1s]
    C -- No --> E[Búsqueda semántica en ChromaDB top_k=3]
    E --> F[Rescoring por términos legales]
    F --> G{¿Hay contexto relevante?}
    G -- No --> H[Informa que no hay información en el corpus]
    G -- Sí --> I[DeepSeek genera respuesta con el contexto]
    I --> J{¿API disponible?<br/>circuit breaker}
    J -- OPEN --> K[Fallback: extrae líneas relevantes del contexto]
    J -- CLOSED --> L[Respuesta del LLM]
    K --> M[Adjunta fuentes y citas]
    L --> M
    D --> N([Usuario recibe respuesta])
    M --> N
```

📷 **CAPTURA:** la web respondiendo una pregunta real con sus citas/fuentes.

---

## 6. Modelo de datos transaccional — OLTP

El sistema usa **dos almacenes transaccionales** según el dominio:

- **SQLite** (`data/chroma_db/books_metadata.db`) — metadatos de los documentos indexados.
- **MongoDB** (`ms-estudiantes`) — registro de estudiantes (servicio independiente).

Además, **ChromaDB** actúa como almacén vectorial (no relacional) de los chunks.

### Modelo Entidad-Relación (OLTP)

```mermaid
erDiagram
    BOOKS ||--o{ CHUNKS : "se divide en"
    BOOKS {
        int     id PK
        string  book_id UK "hash MD5 del nombre"
        string  book_name
        string  file_path
        int     total_pages
        int     total_chunks
        real    file_size_mb
        real    processing_time_seconds
        real    chunk_quality_score
        timestamp processed_date
        string  status
    }
    STATISTICS {
        int     id PK
        date    date UK
        int     total_books
        int     total_chunks
        int     total_pages
        real    storage_size_mb
    }
    CHUNKS {
        string  chunk_id PK "vive en ChromaDB"
        string  book FK
        text    text
        int     word_count
        string  type
        vector  embedding "384 dims"
    }
    STUDENT {
        objectid _id PK
        string   nombre
        string   email UK
        string   programa
        date     fecha
        timestamp createdAt
        timestamp updatedAt
    }
```

> **Nota de diseño:** `BOOKS` (SQLite) y `CHUNKS` (ChromaDB) se relacionan lógicamente por
> `book_name`/`book`. `STATISTICS` es una tabla de agregación diaria mantenida por triggers de
> aplicación (`_update_daily_stats`). `STUDENT` pertenece al microservicio Node.js independiente.

📷 **CAPTURA:** `GET /metadata/stats` mostrando las estadísticas reales de SQLite + ChromaDB.

---

## 7. Arquitectura de la aplicación (C4 / UML)

### Nivel 1 — Diagrama de Contexto (C4)

```mermaid
graph TB
    U([Usuario / Estudiante / Registrador])
    subgraph SYS["RegistroConecta"]
        APP[Sistema RAG SUNARP]
    end
    DS[/"DeepSeek Chat API<br/>(LLM externo)"/]
    PDF[("Corpus SUNARP<br/>PDFs oficiales")]

    U -->|pregunta en español| APP
    APP -->|respuesta + citas| U
    APP -->|prompt + contexto| DS
    DS -->|texto generado| APP
    PDF -->|ingesta| APP
```

### Nivel 2 — Diagrama de Contenedores (C4): microservicios

```mermaid
graph TB
    U([Cliente HTTP / Web])
    U --> GW

    subgraph DOCKER["Docker Compose — red registroconecta"]
        GW["ms-gateway :8000<br/>API Gateway · proxy · CORS"]
        ING["ms-ingesta :8001<br/>Ingesta de PDFs"]
        CON["ms-consulta :8002<br/>Consulta RAG · caché · circuit breaker"]
        MET["ms-metadatos :8003<br/>Metadatos de documentos"]
        EST["ms-estudiantes :3000<br/>Node.js / Express"]
        MONGO[("MongoDB :27017")]
        CHROMA[("ChromaDB + SQLite<br/>volumen ./data")]
    end
    DEEP[/"DeepSeek API"/]

    GW --> ING
    GW --> CON
    GW --> MET
    ING --> CHROMA
    CON --> CHROMA
    CON --> DEEP
    MET --> CHROMA
    EST --> MONGO
```

### Nivel 3 — Componentes de `ms-consulta` (el contenedor más complejo)

```mermaid
graph LR
    REQ[POST /query/ask] --> RAG[RAGSystem<br/>orquestador]
    RAG --> CACHE[Caché en memoria<br/>TTL 300s]
    RAG --> CM[ChromaManager<br/>búsqueda semántica]
    RAG --> SCORE[Rescoring<br/>términos legales]
    RAG --> DC[DeepSeekClient]
    DC --> CB[CircuitBreaker<br/>CLOSED/OPEN/HALF_OPEN]
    CM --> EMB[EmbeddingService<br/>MiniLM multilingüe]
```

📷 **CAPTURA:** `docker compose ps` con los 6 contenedores `Up (healthy)`.

---

## 8. CRUD y funciones de agregación

El sistema expone **dos conjuntos de operaciones CRUD** + **funciones de agregación**.

### 8.1 CRUD de metadatos de documentos (`ms-metadatos`, FastAPI + SQLite)

| Operación | Método + Ruta | Implementación |
|---|---|---|
| **C**reate | (vía `ms-ingesta`) `POST /documents` | Indexa un PDF y registra el libro |
| **R**ead (lista) | `GET /metadata/documents` | `db_manager.get_books_list()` |
| **R**ead (detalle) | `GET /metadata/documents/{book_id}` | `db_manager.get_book_detail()` |
| **D**elete | `DELETE /metadata/documents/{book_id}` | `db_manager.delete_book()` |

### 8.2 CRUD de estudiantes (`ms-estudiantes`, Express + MongoDB)

| Operación | Método + Ruta |
|---|---|
| **C**reate | `POST /api/students` |
| **R**ead | `GET /api/students` · `GET /api/students/:id` |
| **U**pdate | `PUT /api/students/:id` |
| **D**elete | `DELETE /api/students/:id` |

### 8.3 Funciones de agregación

**a) Agregación SQL (SQLite)** — `GET /metadata/stats`
Usa `COUNT`, `SUM`, `AVG` sobre la tabla `books`:

```sql
SELECT COUNT(*)               AS total_books,
       SUM(total_chunks)      AS total_chunks,
       SUM(total_pages)       AS total_pages,
       AVG(chunk_quality_score) AS avg_quality,
       SUM(file_size_mb)      AS total_size_mb
FROM books WHERE status = 'processed';
```

**b) Agregación NoSQL (MongoDB aggregation pipeline)** — `GET /api/students/stats/summary`
*(nuevo en este Sprint)* Agrupa estudiantes por programa y por mes de matrícula:

```js
// Conteo por programa con porcentaje sobre el total
Student.aggregate([
  { $group: { _id: '$programa', total: { $sum: 1 } } },
  { $project: { programa: '$_id', total: 1,
      porcentaje: { $round: [{ $multiply: [{ $divide: ['$total', total] }, 100] }, 1] } } },
  { $sort: { total: -1 } },
]);

// Matrículas agrupadas por año-mes
Student.aggregate([
  { $group: { _id: { $dateToString: { format: '%Y-%m', date: '$fecha' } },
              total: { $sum: 1 } } },
  { $sort: { _id: 1 } },
]);
```

Respuesta de ejemplo:

```json
{
  "total_estudiantes": 42,
  "programas_distintos": 3,
  "por_programa": [
    { "programa": "Ing. de Sistemas", "total": 20, "porcentaje": 47.6 },
    { "programa": "Derecho",          "total": 15, "porcentaje": 35.7 },
    { "programa": "Software",         "total": 7,  "porcentaje": 16.7 }
  ],
  "matriculas_por_mes": [
    { "mes": "2026-03", "total": 18 },
    { "mes": "2026-04", "total": 24 }
  ]
}
```

📷 **CAPTURA:** respuesta JSON de `/metadata/stats` y de `/api/students/stats/summary`.

---

## 9. Cliente Web

El cliente es una **SPA en HTML + JavaScript vanilla** (`templates/index.html`) con identidad
visual SUNARP. Funciones:

- Caja de pregunta en lenguaje natural y render de la respuesta con sus **fuentes/citas**.
- Panel de estado del sistema (health de componentes, métricas de caché).
- Subida de PDFs para indexación.

```mermaid
graph LR
    USER([Usuario]) -->|escribe pregunta| WEB[SPA index.html]
    WEB -->|POST /query/ask| GW[ms-gateway]
    GW --> CON[ms-consulta]
    CON -->|respuesta + fuentes| WEB
    WEB -->|render con citas| USER
```

📷 **CAPTURA:** pantalla principal del cliente web + una respuesta con fuentes resaltadas.

---

## 10. Transacción relevante y reglas de negocio

### Transacción: **Ingesta e indexación de un PDF** (`POST /documents`)

Es la transacción crítica: convierte un documento crudo en conocimiento consultable y debe
mantener la **consistencia** entre el vector store (ChromaDB) y el registro de metadatos (SQLite).

```mermaid
sequenceDiagram
    participant U as Usuario
    participant GW as ms-gateway
    participant IN as ms-ingesta
    participant PP as PDFProcessor
    participant TP as TextProcessor
    participant CH as ChromaDB
    participant DB as SQLite

    U->>GW: POST /documents (archivo PDF)
    GW->>IN: POST /ingest/documents
    IN->>IN: valida extensión .pdf y sanitiza nombre
    IN->>PP: extract_text_with_structure()
    PP->>TP: chunking por párrafos (50–140 palabras)
    TP-->>IN: chunks limpios (sin cabeceras/pies)
    IN->>IN: filtra chunks (≥10 palabras, ≥50 chars)
    alt No hay chunks válidos
        IN-->>U: 422 + elimina archivo (rollback)
    else Chunks válidos
        IN->>CH: store_documents(chunks) [embeddings]
        IN->>DB: register_book(metadata)
        IN-->>U: 201 Created {chunks_processed}
    end
```

### Reglas de negocio

| # | Regla | Dónde se aplica |
|---|---|---|
| RN-01 | Solo se aceptan archivos con extensión `.pdf`. | `ms-ingesta` valida antes de guardar |
| RN-02 | El nombre de archivo se sanitiza (solo `\w . -`) para evitar *path traversal*. | `_safe_filename()` |
| RN-03 | Un chunk es válido solo si tiene **≥10 palabras y ≥50 caracteres**. | filtro de calidad en `_process_single_pdf` |
| RN-04 | Si la extracción no produce chunks válidos, **se borra el archivo** (no queda basura). | rollback en `except ValueError` |
| RN-05 | El `book_id` es determinístico (`MD5` del nombre): re-subir el mismo PDF **actualiza**, no duplica. | `INSERT OR REPLACE` en SQLite |
| RN-06 | El asistente **nunca inventa**: si no hay contexto relevante, lo declara. | prompt de DeepSeek + filtro de relevancia < 0.3 |
| RN-07 | El email de un estudiante es **único**. | índice `unique` en Mongoose (HTTP 409) |

📷 **CAPTURA:** log de `ms-ingesta` mostrando una ingesta exitosa (`Ingested X: N chunks`).

---

## 11. Adopción de DevSecOps

Se integra seguridad en todo el ciclo (**shift-left**) mediante un pipeline de GitHub Actions
(`.github/workflows/ci.yml`) que corre en cada `push` y `pull_request`.

```mermaid
flowchart LR
    DEV[Commit / PR] --> CI{{CI/CD · GitHub Actions}}
    CI --> J1[Python<br/>compile + Bandit SAST + pip-audit]
    CI --> J2[Node.js<br/>npm ci + npm audit]
    CI --> J3[Secret scan<br/>Gitleaks]
    CI --> J4[Trivy<br/>filesystem + Dockerfiles]
    J1 --> REP[Reporte de hallazgos]
    J2 --> REP
    J3 --> REP
    J4 --> REP
    REP --> DEP[Despliegue en la nube]
```

### Controles implementados

| Etapa DevSecOps | Herramienta | Qué protege |
|---|---|---|
| **SAST** (código Python) | Bandit | Patrones inseguros (inyección, secretos hardcodeados) |
| **SCA** dependencias Python | pip-audit | CVEs en librerías de `requirements.txt` |
| **SCA** dependencias Node | `npm audit` | CVEs en paquetes npm |
| **Secret scanning** | Gitleaks | Claves/API keys filtradas en el historial git |
| **Escaneo IaC + FS** | Trivy | Vulnerabilidades y malas configuraciones en Dockerfiles |
| **Gestión de secretos** | `.env` + `.gitignore` + `.dockerignore` | `DEEPSEEK_API_KEY` nunca se commitea ni entra a la imagen |
| **Hardening de runtime** | Healthchecks Docker + Circuit Breaker | Disponibilidad y tolerancia a fallos |

📷 **CAPTURA:** ejecución verde del workflow en la pestaña *Actions* de GitHub.

---

## 12. Plataforma en la nube

### Estrategia de despliegue

Todo el sistema está **contenedorizado** (`docker-compose.yml`), lo que lo hace portable a
cualquier proveedor de nube con soporte de contenedores.

```mermaid
graph TB
    subgraph CLOUD["Proveedor Cloud (p. ej. Azure / AWS / Render)"]
        LB[Load Balancer / Ingress]
        subgraph CONT["Contenedores (Compose / Kubernetes)"]
            GW[ms-gateway]
            ING[ms-ingesta]
            CON[ms-consulta]
            MET[ms-metadatos]
            EST[ms-estudiantes]
        end
        VOL[("Volumen persistente<br/>ChromaDB + SQLite")]
        DBM[("MongoDB gestionado")]
    end
    INET([Internet]) --> LB --> GW
    ING --> VOL
    CON --> VOL
    MET --> VOL
    EST --> DBM
    CON -->|HTTPS| EXT[/DeepSeek API/]
```

### Operaciones (DevOps)

| Aspecto | Implementación |
|---|---|
| **Build & deploy** | `docker compose up --build` (dev con hot-reload) / `-f docker-compose.yml` (prod) |
| **Configuración** | Variables de entorno vía `.env` / secretos del proveedor |
| **Observabilidad** | Healthchecks por servicio + `/health` agregado en el gateway |
| **Persistencia** | Volumen `./data` (ChromaDB/SQLite) y volumen `mongo_data` (MongoDB) |
| **Escalado** | Servicios *stateless* (gateway, consulta) replicables horizontalmente |
| **Recursos** | ≥6–8 GB RAM (sentence-transformers + PyTorch en memoria) |

📷 **CAPTURA:** panel del proveedor cloud con los servicios desplegados (o `docker stats`).

---

## 13. Validación de la solución (MVP) con early adopters

### Alcance del MVP

El MVP entrega el flujo completo **pregunta → respuesta citada** sobre el corpus real de
acuerdos plenarios SUNARP, accesible desde la web y la API.

### Plan de validación

```mermaid
graph LR
    A[Reclutar early adopters<br/>estudiantes Derecho/Sistemas] --> B[Sesión guiada<br/>5–8 preguntas reales]
    B --> C[Medir:<br/>utilidad, claridad, citas correctas]
    C --> D[Encuesta + entrevista]
    D --> E[Backlog priorizado<br/>de mejoras]
```

### Instrumento de medición (resumen)

| Métrica | Cómo se mide | Meta MVP |
|---|---|---|
| Utilidad percibida | Encuesta 1–5 | ≥ 4.0 promedio |
| Respuestas con cita correcta | Revisión manual de N respuestas | ≥ 80% |
| Tiempo a respuesta | Métricas de caché / logs | < 30 s (sin caché), < 1 s (con caché) |
| Tasa de "no sé" indebida | Revisión de falsos negativos | < 15% |
| NPS / recomendación | "¿Lo recomendarías?" | ≥ 60% sí |

### Evidencia a recolectar

- 📷 **CAPTURA:** resultados de la encuesta (gráfico de barras de satisfacción).
- 📷 **CAPTURA:** tabla de preguntas probadas con veredicto (✅ correcta / ⚠️ parcial / ❌ falla).
- 📝 Quotes textuales de 2–3 early adopters.

> **Resultado esperado del Sprint 2:** MVP validado con al menos **5 early adopters**, con
> evidencia cuantitativa (encuesta) y cualitativa (entrevistas) que alimenta el backlog del
> siguiente sprint.

---

## Anexo: mapeo rúbrica → artefactos

| # | Punto de la rúbrica | Estado | Artefacto / evidencia |
|---|---|---|---|
| 1 | Portada | ✅ | §1 (completar fotos y video) |
| 2 | Tabla de contenido | ✅ | §2 |
| 3 | Reto / ODS | ✅ | §3 |
| 4 | Lean Canvas + propuesta | ✅ | §4 (diagrama Mermaid) |
| 5 | Mapa de procesos | ✅ | §5 (mapa + BPMN) |
| 6 | Modelo OLTP (E-R) | ✅ | §6 (`database_manager.py`, `Student.js`) |
| 7 | Arquitectura C4/UML | ✅ | §7 (3 niveles C4) |
| 8 | CRUD + agregación | ✅ | §8 (`ms-metadatos`, `students.js` — **agregación nueva**) |
| 9 | Cliente Web | ✅ | §9 (`templates/index.html`) |
| 10 | Transacción + reglas de negocio | ✅ | §10 (`ms-ingesta/main.py`) |
| 11 | DevSecOps | ✅ | §11 (`.github/workflows/ci.yml`, `.dockerignore`) |
| 12 | Plataforma en la nube | ✅ | §12 (`docker-compose.yml`) |
| 13 | Validación MVP early adopters | 🟡 | §13 (plan listo; ejecutar sesiones y adjuntar evidencia) |

> **Pendiente para cerrar el Sprint 2:** ejecutar las sesiones con early adopters (§13),
> capturar las pantallas marcadas con 📷 e insertar fotos/video en la portada (§1).
