# Prompt para generar el informe técnico con Claude

> Copia el bloque de abajo y pégalo en Claude. Reemplaza lo que está entre `<...>` antes de
> enviarlo. Sirve tanto para redactar el informe como para producir los gráficos (Mermaid).

---

## 📋 Prompt (copiar desde aquí)

```
Actúa como un ingeniero de software senior y redactor técnico académico. Vas a elaborar el
INFORME TÉCNICO del proyecto universitario "RegistroConecta" para el curso de Ingeniería de
Sistemas (FISI - UNMSM), siguiendo la rúbrica de "Presentación del Proyecto (Sprints)".

== CONTEXTO DEL PROYECTO ==
RegistroConecta es un sistema RAG (Retrieval-Augmented Generation) que responde preguntas en
español sobre normativa registral de la SUNARP (Perú), citando siempre la fuente oficial y sin
alucinar. Está implementado como arquitectura de microservicios:
- ms-gateway (FastAPI, :8000): API Gateway, proxy y CORS.
- ms-ingesta (FastAPI, :8001): ingesta de PDFs, chunking, embeddings → ChromaDB + SQLite.
- ms-consulta (FastAPI, :8002): búsqueda semántica, generación con DeepSeek, caché y circuit breaker.
- ms-metadatos (FastAPI, :8003): metadatos de documentos (SQLite + ChromaDB), CRUD + agregación.
- ms-estudiantes (Node.js/Express + MongoDB, :3000): CRUD de estudiantes + agregación.
Embeddings: paraphrase-multilingual-MiniLM-L12-v2. LLM: deepseek-chat. Orquestación: Docker Compose.
DevSecOps: GitHub Actions con Bandit, pip-audit, npm audit, Gitleaks y Trivy.

== ALCANCE A REDACTAR ==
<Sprint 1 = puntos 1 al 10  |  Sprint 2 = puntos 1 al 13>. Cubre exactamente estos puntos:
1. Portada (proyecto, equipo, integrantes con rol, video).
2. Tabla de contenido.
3. Reto/problema abordado alineado a ODS.
4. Modelo de negocio (Lean Canvas) y propuesta de solución con su diferencial.
5. Mapa de procesos del negocio + diagrama del proceso a automatizar.
6. Modelo de datos transaccional OLTP (E-R o UML).
7. Arquitectura de la aplicación (modelo C4 o UML).
8. CRUD y funciones de agregación.
9. Cliente Web o Mobile.
10. Transacción relevante con sus reglas de negocio.
<Solo para Sprint 2, añade:>
11. Adopción de DevSecOps.
12. Plataforma en la nube (desarrollo y operaciones).
13. Validación de la solución (MVP) con early adopters.

== ESTILO Y FORMATO ==
- Español, registro ACADÉMICO-PROFESIONAL: claro, preciso, en tercera persona, sin relleno ni
  marketing exagerado. Frases afirmativas y verificables.
- Estructura el documento con encabezados Markdown numerados EXACTAMENTE como la rúbrica.
- Cada sección debe tener: un párrafo introductorio que explique el "qué y por qué", seguido del
  artefacto (tabla, diagrama o código).
- Usa tablas para comparaciones, reglas de negocio y mapeos.
- Justifica las decisiones de diseño (por qué microservicios, por qué RAG con citas, etc.).
- Termina con un anexo que mapee cada punto de la rúbrica a su artefacto y estado (✅/🟡).

== GRÁFICOS (MUY IMPORTANTE) ==
Genera TODOS los diagramas en sintaxis Mermaid dentro de bloques ```mermaid para que se rendericen
como imágenes. Incluye como mínimo:
- Lean Canvas (graph TB con los 9 bloques).
- Mapa de procesos (graph LR: estratégicos / clave / soporte) + un flowchart BPMN del proceso principal.
- Modelo E-R OLTP (erDiagram) con PK/FK/UK y tipos.
- Arquitectura C4 nivel 1 (contexto) y nivel 2 (contenedores) en graph TB.
- Diagrama de secuencia (sequenceDiagram) de la transacción relevante.
<Para Sprint 2:> pipeline DevSecOps (flowchart) y diagrama de despliegue en la nube (graph TB).
Reglas para Mermaid: etiquetas entre comillas si llevan paréntesis o caracteres especiales; usa
<br/> para saltos de línea dentro de nodos; verifica que cada diagrama sea sintácticamente válido
(pegable en mermaid.live sin errores).

== EVIDENCIAS ==
Donde corresponda una captura de pantalla del sistema real, inserta un marcador en negrita
"📷 CAPTURA: <descripción de lo que debe mostrar>" para que el equipo sepa exactamente qué adjuntar.

== ENTREGABLE ==
Devuelve un único archivo Markdown llamado "INFORME-TECNICO-SPRINT<N>.md", listo para pegar en
Google Documents, con los diagramas Mermaid exportables como imagen. No incluyas explicaciones
fuera del documento; entrega solo el informe.
```

---

## 🔧 Cómo convertir los diagramas Mermaid en imágenes para Google Docs

1. Abre [https://mermaid.live](https://mermaid.live).
2. Pega un bloque ` ```mermaid ` (sin las comillas triples) en el editor de la izquierda.
3. Exporta como **PNG** o **SVG** (menú *Actions → Download*).
4. Inserta la imagen en Google Docs (*Insertar → Imagen → Subir desde el ordenador*).
5. Repite por cada diagrama. Mantén el mismo set de imágenes en informe y diapositivas.

## ✅ Checklist de calidad antes de entregar

- [ ] Las imágenes del informe son las mismas que usarás en las diapositivas.
- [ ] La portada tiene fotos, rol de cada integrante y el video vinculado y accesible.
- [ ] Cada sección numerada coincide con la rúbrica.
- [ ] Todos los diagramas Mermaid renderizan sin error en mermaid.live.
- [ ] Las capturas 📷 fueron reemplazadas por imágenes reales del sistema.
- [ ] El video presenta el proyecto en los primeros 15 segundos y dura lo indicado.
