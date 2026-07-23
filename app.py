# app.py (OPTIMIZADO PARA NUEVA IMPLEMENTACIÓN)
from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import time
import logging
from datetime import datetime
from typing import Dict, Any
import threading
from werkzeug.utils import secure_filename

from src.rag_system import RAGSystem
from config import Config

# Configuración de logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("app.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

# Configuración de la aplicación
app.config.update(
    {
        "SECRET_KEY": os.getenv("SECRET_KEY", "dev-key-change-in-production"),
        "MAX_CONTENT_LENGTH": 16 * 1024 * 1024,
        "JSON_SORT_KEYS": False,
        "ENV": os.getenv("FLASK_ENV", "development"),
        "UPLOAD_FOLDER": Config.PDFS_DIR,
    }
)

# Variables globales del sistema
rag_system = None
app_start_time = datetime.now()
system_initialized = False
initialization_lock = threading.Lock()


def initialize_rag_system() -> bool:
    """Inicializa el sistema RAG de manera robusta."""
    global rag_system

    try:
        logger.info("🔄 Inicializando RAGSystem...")

        # Configuración optimizada para la nueva implementación
        rag_system = RAGSystem(
            {
                "processing_mode": "balanced",  # balanced, fast, thorough
                "chunk_strategy": "adaptive",
                "enable_cache": True,
                "max_workers": 2,
                "min_chunk_quality": 0.3,
            }
        )

        logger.info("✅ RAGSystem inicializado correctamente")
        return True

    except Exception as e:
        logger.error(f"❌ Error crítico inicializando RAGSystem: {e}")
        return False


def ensure_directories():
    """Verifica y crea directorios críticos."""
    critical_dirs = {
        "PDFs": Config.PDFS_DIR,
        "ChromaDB": Config.CHROMA_DIR,
        "Logs": "./logs",
        "Data": "./data",
    }

    for name, path in critical_dirs.items():
        try:
            os.makedirs(path, exist_ok=True)
            logger.info(f"📁 Directorio {name}: {path}")
        except Exception as e:
            logger.error(f"❌ Error creando directorio {name}: {e}")


def check_chroma_status() -> bool:
    """Verifica si ChromaDB tiene documentos."""
    try:
        if rag_system and hasattr(rag_system, "chroma_manager"):
            stats = rag_system.chroma_manager.get_collection_stats()
            return stats.get("total_documents", 0) > 0
        return False
    except Exception as e:
        logger.warning(f"⚠️ No se pudo verificar estado de ChromaDB: {e}")
        return False


def initialize_application():
    global system_initialized

    with initialization_lock:
        if system_initialized:
            return True

        logger.info("🚀 Iniciando RegistroConecta...")

        # Crear directorios
        ensure_directories()

        # Inicializar sistema RAG
        if not initialize_rag_system():
            logger.critical("🚨 Sistema RAG no disponible")
            system_initialized = True
            return False

        # Verificar si necesitamos procesar PDFs iniciales
        chroma_has_data = check_chroma_status()

        if not chroma_has_data:
            logger.info("📭 ChromaDB vacío, procesando PDFs existentes...")
            process_initial_pdfs()
        else:
            logger.info(
                "📊 ChromaDB ya contiene datos, omitiendo procesamiento inicial"
            )

        system_initialized = True
        logger.info("🎯 Aplicación inicializada correctamente")
        return True


def process_initial_pdfs():
    """Procesa PDFs existentes al iniciar la aplicación."""
    if not rag_system:
        return

    try:
        # Usar el método directo para obtener PDFs
        pdfs_dir = Config.PDFS_DIR
        if not os.path.exists(pdfs_dir):
            logger.info("📭 Directorio de PDFs no existe")
            return

        pdf_files = [f for f in os.listdir(pdfs_dir) if f.lower().endswith(".pdf")]

        if not pdf_files:
            logger.info("📭 No se encontraron PDFs en el directorio")
            return

        logger.info(f"📚 Encontrados {len(pdf_files)} PDFs para procesamiento inicial")

        # Procesar en modo balanced para mejor calidad/velocidad
        start_time = time.time()
        result = rag_system.process_and_index_pdfs(strategy="balanced")

        processing_time = time.time() - start_time

        if result.get("success"):
            data = result.get("data", {})
            logger.info(
                f"✅ Procesamiento inicial completado: "
                f"{data.get('processed_books', 0)} PDFs, "
                f"{data.get('total_chunks', 0)} chunks, "
                f"{processing_time:.2f}s"
            )
        else:
            logger.warning(
                f"⚠️ Procesamiento inicial con errores: {result.get('message')}"
            )

    except Exception as e:
        logger.error(f"❌ Error en procesamiento inicial: {e}")


# Decorador para operaciones seguras
def safe_rag_operation(operation):
    """Decorador para operaciones seguras con el RAG system."""

    def wrapper(*args, **kwargs):
        # Inicializar si es necesario
        if not system_initialized:
            if not initialize_application():
                return jsonify(
                    {
                        "success": False,
                        "message": "Sistema no disponible",
                        "bot": "Regi",
                        "timestamp": datetime.now().isoformat(),
                    }
                ), 503

        if not rag_system:
            return jsonify(
                {
                    "success": False,
                    "message": "Sistema RAG no inicializado",
                    "bot": "Regi",
                    "timestamp": datetime.now().isoformat(),
                }
            ), 503

        try:
            return operation(*args, **kwargs)
        except Exception as e:
            logger.error(f"❌ Error en operación RAG: {e}")
            return jsonify(
                {
                    "success": False,
                    "message": f"Error del sistema: {str(e)}",
                    "bot": "Regi",
                    "timestamp": datetime.now().isoformat(),
                }
            ), 500

    wrapper.__name__ = operation.__name__
    return wrapper


# Rutas de la aplicación


@app.route("/")
def home():
    """Página principal con estado del sistema."""
    if not system_initialized:
        initialize_application()

    try:
        system_info = {
            "app_name": "RegistroConecta",
            "version": "2.0.0",
            "status": "active" if rag_system else "degraded",
            "start_time": app_start_time.isoformat(),
            "uptime": str(datetime.now() - app_start_time),
            "initialized": system_initialized,
        }

        if rag_system:
            status_response = rag_system.get_system_status()
            if status_response.get("success"):
                system_data = status_response.get("data", {})

                # Manejar correctamente chroma_db stats
                chroma_stats = system_data.get("chroma_db", {})
                if isinstance(chroma_stats, dict):
                    system_info["chroma_db"] = chroma_stats
                else:
                    system_info["chroma_db"] = {
                        "total_documents": 0,
                        "status": "unknown",
                    }

                # Agregar otros datos del sistema
                system_info.update(
                    {
                        "system": system_data.get("system", {}),
                        "database": system_data.get("database", {}),
                        "config": system_data.get("config", {}),
                    }
                )

        return render_template("index.html", stats=system_info)

    except Exception as e:
        logger.error(f"❌ Error en página principal: {e}")
        return render_template(
            "index.html",
            stats={
                "error": f"Error cargando estadísticas: {str(e)}",
                "status": "error",
                "initialized": system_initialized,
            },
        )


@app.route("/ask", methods=["POST"])
@safe_rag_operation
def ask_question():
    """Endpoint para hacer preguntas al sistema RAG."""
    data = request.get_json()

    if not data:
        return jsonify(
            {
                "success": False,
                "message": "Datos JSON requeridos",
                "bot": "Regi",
                "timestamp": datetime.now().isoformat(),
            }
        ), 400

    question = data.get("question", "").strip()
    use_cache = data.get("use_cache", True)

    if not question:
        return jsonify(
            {
                "success": False,
                "message": "La pregunta no puede estar vacía",
                "bot": "Regi",
                "timestamp": datetime.now().isoformat(),
            }
        ), 400

    if len(question) > 1000:
        return jsonify(
            {
                "success": False,
                "message": "La pregunta es demasiado larga (máximo 1000 caracteres)",
                "bot": "Regi",
                "timestamp": datetime.now().isoformat(),
            }
        ), 400

    logger.info(f"🔍 Pregunta recibida: '{question[:100]}...'")

    try:
        start_time = time.time()
        response = rag_system.ask_question(question, use_cache=use_cache)
        processing_time = time.time() - start_time

        # ✅ CORRECCIÓN: Actualizar la respuesta directamente, no en 'data'
        if response.get("success"):
            # Agregar métricas adicionales a la respuesta principal
            response["processing_time_seconds"] = round(processing_time, 2)
            response["question_length"] = len(question)

            # Si ya existe processing_time, mantenerlo también
            if "processing_time" not in response:
                response["processing_time"] = processing_time

        logger.info(
            f"✅ Pregunta procesada en {processing_time:.2f}s - "
            f"Resultados: {response.get('results_count', 0)}"
        )  # ← Cambiado también

        return jsonify(response)

    except Exception as e:
        logger.error(f"❌ Error procesando pregunta: {e}")
        return jsonify(
            {
                "success": False,
                "message": f"Error procesando tu pregunta: {str(e)}",
                "bot": "Regi",
                "timestamp": datetime.now().isoformat(),
            }
        ), 500


@app.route("/upload-pdf", methods=["POST"])
def upload_pdf():
    """Endpoint para subir y procesar PDFs individuales."""
    if not system_initialized:
        initialize_application()

    if not rag_system:
        return jsonify(
            {
                "success": False,
                "message": "Sistema no inicializado",
                "timestamp": datetime.now().isoformat(),
            }
        ), 503

    if "pdf" not in request.files:
        return jsonify(
            {
                "success": False,
                "message": "No se encontró archivo PDF",
                "timestamp": datetime.now().isoformat(),
            }
        ), 400

    pdf_file = request.files["pdf"]

    if pdf_file.filename == "":
        return jsonify(
            {
                "success": False,
                "message": "No se seleccionó archivo",
                "timestamp": datetime.now().isoformat(),
            }
        ), 400

    if not pdf_file.filename.lower().endswith(".pdf"):
        return jsonify(
            {
                "success": False,
                "message": "El archivo debe ser PDF",
                "timestamp": datetime.now().isoformat(),
            }
        ), 400

    try:
        # Guardar archivo de manera segura
        filename = secure_filename(pdf_file.filename)
        file_path = os.path.join(Config.PDFS_DIR, filename)
        pdf_file.save(file_path)

        logger.info(f"📄 PDF subido: {filename}")

        # Procesar PDF usando el PDFProcessor directamente
        start_time = time.time()

        # Extraer chunks del PDF
        chunks = rag_system.pdf_processor.extract_text_with_structure(
            file_path, "adaptive"
        )

        if not chunks:
            os.remove(file_path)  # Limpiar archivo si falla
            return jsonify(
                {
                    "success": False,
                    "message": "No se pudo extraer contenido del PDF",
                    "timestamp": datetime.now().isoformat(),
                }
            ), 400

        # Filtrar chunks por calidad
        valid_chunks = []
        for chunk in chunks:
            if (
                chunk.get("word_count", 0) >= 10
                and len(chunk.get("text", "").strip()) >= 50
            ):
                valid_chunks.append(chunk)

        if not valid_chunks:
            os.remove(file_path)
            return jsonify(
                {
                    "success": False,
                    "message": "No se encontraron chunks válidos en el PDF",
                    "timestamp": datetime.now().isoformat(),
                }
            ), 400

        # Indexar chunks en ChromaDB
        indexing_result = rag_system._index_chunks(valid_chunks)

        # Registrar en base de datos
        book_data = {
            "book_id": rag_system._generate_book_id(filename),
            "book_name": filename,
            "file_path": file_path,
            "total_chunks": len(valid_chunks),
            "chunk_type": "uploaded",
            "status": "processed",
            "uploaded_at": datetime.now().isoformat(),
        }

        try:
            rag_system.db_manager.register_book(book_data)
        except Exception as db_error:
            logger.warning(f"⚠️ Error registrando en BD (continuando): {db_error}")

        processing_time = time.time() - start_time

        response_data = {
            "success": True,
            "message": f"PDF procesado correctamente: {len(valid_chunks)} chunks creados",
            "filename": filename,
            "chunks_processed": len(valid_chunks),
            "processing_time_seconds": round(processing_time, 2),
            "indexing_success": indexing_result.get("success", False),
            "timestamp": datetime.now().isoformat(),
        }

        logger.info(
            f"✅ PDF {filename} procesado: {len(valid_chunks)} chunks en {processing_time:.2f}s"
        )

        return jsonify(response_data)

    except Exception as e:
        logger.error(f"❌ Error subiendo PDF: {e}")
        # Intentar limpiar archivo en caso de error
        try:
            if "file_path" in locals():
                os.remove(file_path)
        except:
            pass

        return jsonify(
            {
                "success": False,
                "message": f"Error procesando PDF: {str(e)}",
                "timestamp": datetime.now().isoformat(),
            }
        ), 500


@app.route("/process-pdfs", methods=["POST"])
@safe_rag_operation
def process_all_pdfs():
    """Endpoint para procesar todos los PDFs del directorio."""
    try:
        data = request.get_json() or {}
        strategy = data.get("strategy", "balanced")  # balanced, fast, thorough

        logger.info(f"🔄 Iniciando procesamiento de PDFs con estrategia: {strategy}")

        start_time = time.time()
        result = rag_system.process_and_index_pdfs(strategy=strategy)
        processing_time = time.time() - start_time

        # Añadir tiempo de procesamiento a la respuesta
        if result.get("success") and "data" in result:
            result["data"]["processing_time_seconds"] = round(processing_time, 2)
            result["data"]["strategy_used"] = strategy

        logger.info(f"✅ Procesamiento completado en {processing_time:.2f}s")

        return jsonify(result)

    except Exception as e:
        logger.error(f"❌ Error procesando PDFs: {e}")
        return jsonify(
            {
                "success": False,
                "message": f"Error procesando PDFs: {str(e)}",
                "timestamp": datetime.now().isoformat(),
            }
        ), 500


@app.route("/system-status")
def system_status():
    """Endpoint para verificar estado completo del sistema."""
    try:
        system_status = {
            "app_name": "RegistroConecta",
            "version": "2.0.0",
            "status": "active" if rag_system else "degraded",
            "timestamp": datetime.now().isoformat(),
            "uptime": str(datetime.now() - app_start_time),
            "environment": app.config["ENV"],
            "initialized": system_initialized,
        }

        if rag_system:
            rag_status = rag_system.get_system_status()
            if rag_status.get('success'):
                rag_data = rag_status.get('data', {})
                system_status['rag_system'] = rag_data
                system_status['cache_performance'] = rag_data.get('cache_performance', {})

            # Estado de componentes
            system_status["components"] = {
                "pdf_processor": "active",
                "chroma_db": "active" if check_chroma_status() else "empty",
                "database": "active",
                "llm_client": "active",
            }
        else:
            system_status.update({
                'rag_system': 'unavailable',
                'cache_performance': {},
                'components': {
                    'pdf_processor': 'unknown',
                    'chroma_db': 'unknown',
                    'database': 'unknown',
                    'llm_client': 'unknown'
                }
            })

        return jsonify(
            {
                "success": True,
                "data": system_status,
                "timestamp": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        logger.error(f"❌ Error obteniendo estado del sistema: {e}")
        return jsonify(
            {
                "success": False,
                "message": str(e),
                "timestamp": datetime.now().isoformat(),
            }
        ), 500

@app.route('/health')
def health():
    """
    Estado de salud del sistema con el circuit breaker de DeepSeek.
    Táctica ISO 25010: Reliability — Fault Tolerance.
    """
    cb_status: Dict[str, Any] = {}
    deepseek_state = 'unknown'

    if rag_system and hasattr(rag_system, 'deepseek_client'):
        cb_status     = rag_system.deepseek_client.circuit_breaker.get_status()
        deepseek_state = cb_status.get('state', 'unknown')

    if not system_initialized:
        overall = 'starting'
    elif deepseek_state == 'OPEN':
        overall = 'degraded'
    else:
        overall = 'healthy'

    data = {
        'status': overall,
        'uptime': str(datetime.now() - app_start_time),
        'environment': app.config['ENV'],
        'components': {
            'rag_system': 'active' if rag_system else 'unavailable',
            'chroma_db':  'active' if check_chroma_status() else 'empty',
            'deepseek_api': (
                'available'    if deepseek_state == 'CLOSED'    else
                'probing'      if deepseek_state == 'HALF_OPEN' else
                'circuit_open' if deepseek_state == 'OPEN'      else
                'unknown'
            ),
        },
        'circuit_breaker': cb_status,
    }

    status_code = 200 if overall == 'healthy' else 503
    return jsonify({
        'success': overall != 'degraded',
        'data': data,
        'timestamp': datetime.now().isoformat(),
    }), status_code


@app.route('/clear-cache', methods=['POST'])
@safe_rag_operation
def clear_cache():
    """Limpia la cache del sistema."""
    try:
        rag_system.clear_cache()
        logger.info("🧹 Cache limpiada manualmente")

        return jsonify(
            {
                "success": True,
                "message": "Cache limpiada correctamente",
                "timestamp": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        logger.error(f"❌ Error limpiando cache: {e}")
        return jsonify(
            {
                "success": False,
                "message": f"Error limpiando cache: {str(e)}",
                "timestamp": datetime.now().isoformat(),
            }
        ), 500


@app.route("/api/pdfs")
@safe_rag_operation
def get_pdfs_list():
    """Obtiene lista de PDFs disponibles."""
    try:
        pdfs_dir = Config.PDFS_DIR
        if not os.path.exists(pdfs_dir):
            return jsonify(
                {
                    "success": True,
                    "data": {"pdfs": []},
                    "timestamp": datetime.now().isoformat(),
                }
            )

        pdf_files = [f for f in os.listdir(pdfs_dir) if f.lower().endswith(".pdf")]

        return jsonify(
            {
                "success": True,
                "data": {"pdfs": pdf_files, "count": len(pdf_files)},
                "timestamp": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        logger.error(f"❌ Error obteniendo lista de PDFs: {e}")
        return jsonify(
            {
                "success": False,
                "message": f"Error obteniendo PDFs: {str(e)}",
                "timestamp": datetime.now().isoformat(),
            }
        ), 500


# Servir archivos estáticos
@app.route("/static/<path:filename>")
def serve_static(filename):
    return send_from_directory("static", filename)


if __name__ == "__main__":
    # Inicializar la aplicación inmediatamente
    initialize_application()

    # Configuración del servidor
    host = os.getenv("FLASK_HOST", "0.0.0.0")
    port = int(os.getenv("FLASK_PORT", 5000))
    debug = app.config["ENV"] == "development"

    logger.info(f"🚀 Servidor listo en http://{host}:{port}")
    logger.info(f"🔧 Modo debug: {debug}")
    logger.info(f"📊 Sistema inicializado: {system_initialized}")
    logger.info(f"📁 PDFs en: {Config.PDFS_DIR}")

    app.run(debug=debug, host=host, port=port)

