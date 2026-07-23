# src/rag_system.py
import os
import re
import time
import hashlib
import functools
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from .pdf_processor import PDFProcessor
from .chroma_manager import ChromaManager
from .database_manager import DatabaseManager
from .deepseek_client import DeepSeekClient
from config import Config

logger = logging.getLogger(__name__)


def cached_query(method):
    """
    Decorador de Performance Efficiency (ISO 25010 — Time Behaviour).

    Intercepts ask_question before it runs:
      - HIT:  devuelve la respuesta cacheada y registra tiempo_con_cache.
      - MISS: ejecuta el método real, registra tiempo_sin_cache y cachea el resultado.

    Las métricas acumuladas (hit_rate, speedup_factor, total_time_saved) quedan
    disponibles vía RAGSystem.get_cache_metrics().
    """
    @functools.wraps(method)
    def wrapper(self, question: str, use_cache: bool = True):
        self._system_state['total_queries'] += 1
        self._system_state['last_activity'] = datetime.now().isoformat()

        cache_key = self._generate_cache_key(question)

        if use_cache and self.config.get('enable_cache'):
            t0 = time.perf_counter()
            cached = self._get_cached_response(cache_key)
            if cached is not None:
                elapsed = time.perf_counter() - t0
                self._record_cache_hit(elapsed)
                self._system_state['successful_queries'] += 1
                cached['from_cache'] = True
                return cached

        # Cache miss — ejecutar el método real y medir tiempo real de LLM+búsqueda
        t0 = time.perf_counter()
        result = method(self, question, use_cache=False)
        elapsed = time.perf_counter() - t0
        self._record_cache_miss(elapsed)

        if use_cache and self.config.get('enable_cache') and result.get('success'):
            self._cache_response(cache_key, result)

        return result

    return wrapper


class RAGSystem:
    """
    Sistema RAG optimizado - Balance perfecto entre funcionalidad y simplicidad.
    """
    
    def __init__(self, config: Optional[Dict] = None):
        # Configuración minimalista pero efectiva
        self.config = {
            'processing_mode': 'balanced',  # balanced, fast, thorough
            'max_workers': 2,
            'enable_cache': True,
            'chunk_strategy': 'adaptive',
            'top_k_results': Config.TOP_K_RESULTS,
            'max_context_length': 4000,
            'cache_ttl': 300,  # 5 minutos
            'min_chunk_quality': 0.3
        }
        
        if config:
            self.config.update(config)
        
        # Inicializar componentes esenciales
        self.pdf_processor = PDFProcessor({
            'chunk_strategy': self.config['chunk_strategy'],
            'quality_metrics': True
        })
        self.chroma_manager = ChromaManager()
        self.db_manager = DatabaseManager()
        self.deepseek_client = DeepSeekClient()
        self.bot_name = "Regi"
        
        # Estado del sistema
        self._query_cache = {}
        self._system_state = {
            'total_queries': 0,
            'successful_queries': 0,
            'total_books_processed': 0,
            'total_chunks_indexed': 0,
            'last_activity': datetime.now().isoformat()
        }

        # Métricas de caché — ISO 25010: Performance Efficiency / Time Behaviour
        self._cache_metrics = {
            'hits': 0,
            'misses': 0,
            'avg_time_with_cache_s': 0.0,
            'avg_time_without_cache_s': 0.0,
            'total_time_saved_s': 0.0,
            'last_reset': datetime.now().isoformat(),
        }
        
        logger.info("🚀 RAGSystem inicializado - Modo: %s", self.config['processing_mode'])

    @cached_query
    def ask_question(self, question: str, use_cache: bool = True) -> Dict:
        """
        Procesa preguntas contra el corpus RAG.
        La gestión de caché y métricas ISO 25010 corre en @cached_query.
        """
        start_time = time.time()

        if not question or not question.strip():
            return self._create_response(
                success=False,
                message="Por favor, ingresa una pregunta válida",
                data={'processing_time': time.time() - start_time}
            )

        question = question.strip()
        logger.info("🔍 Procesando pregunta (cache miss): '%s'", question[:80])

        try:
            search_results = self.chroma_manager.search_documents(
                query=question,
                top_k=self.config['top_k_results']
            )

            logger.info("📚 Resultados de búsqueda: %d documentos", len(search_results))
            for i, result in enumerate(search_results[:3]):
                logger.debug("📊 Resultado #%d: %s p%s - sim=%.3f",
                             i + 1, result['metadata']['book'],
                             result['metadata']['page'], result['similarity_score'])

            if not search_results:
                return self._build_no_results_response(question, start_time)

            context_data = self._build_context_optimized(search_results, question)
            logger.info("📝 Contexto: %d chars, %d fuentes",
                        context_data['total_length'], len(context_data['sources']))

            answer = self.deepseek_client.generate_response(
                context=context_data['context'],
                question=question
            )

            response_data = {
                'sources': context_data['sources'],
                'results_count': len(context_data['sources']),
                'processing_time': time.time() - start_time,
                'from_cache': False,
                'context_quality': context_data['quality_score']
            }

            response = self._create_response(success=True, message=answer, data=response_data)
            self._system_state['successful_queries'] += 1
            return response

        except Exception as e:
            logger.error("❌ Error procesando pregunta '%s': %s", question, e)
            return self._build_error_response(question, e, start_time)

    def _build_context_optimized(self, search_results: List[Dict], question: str) -> Dict:
        """Construye contexto optimizado y estructurado para mejores respuestas"""
        if not search_results:
            return {'context': '', 'sources': [], 'total_length': 0, 'quality_score': 0}
        
        # DIAGNÓSTICO DETALLADO
        logger.info("🔍 DIAGNÓSTICO - Analizando resultados para contexto:")
        relevant_chunks = []
        
        for i, result in enumerate(search_results):
            book = result['metadata']['book']
            page = result['metadata']['page']
            score = result['similarity_score']
            text = result['text']
            
            # Calcular relevancia específica para la pregunta
            relevance_to_question = self._calculate_question_relevance(question, text, score)
            
            chunk_info = {
                'text': text,
                'metadata': result['metadata'],
                'similarity_score': score,
                'relevance_to_question': relevance_to_question,
                'book': book,
                'page': page
            }
            
            relevant_chunks.append(chunk_info)
            
            logger.info(f"   {i+1}. {book} p{page} - score: {score:.3f}, relevancia: {relevance_to_question:.3f}")
        
        # FILTRAR Y PRIORIZAR chunks más relevantes para la pregunta específica
        filtered_chunks = self._filter_relevant_chunks(question, relevant_chunks)
        
        # CONSTRUIR CONTEXTO ESTRUCTURADO
        context_parts = []
        sources = []
        total_length = 0
        
        # Instrucciones específicas para el modelo
        context_parts.append("INSTRUCCIONES: Basarte ÚNICAMENTE en la información proporcionada. Ser específico y citar textualmente cuando sea posible.")
        context_parts.append(f"PREGUNTA DEL USUARIO: {question}")
        context_parts.append("DOCUMENTOS RELEVANTES:")
        
        for i, chunk in enumerate(filtered_chunks):
            # Formatear cada chunk de manera clara
            chunk_text = f"""
--- DOCUMENTO {i+1} ---
Fuente: {chunk['book']}, Página {chunk['page']}
Relevancia: {chunk['relevance_to_question']:.3f}
Contenido: {chunk['text']}
"""
            context_parts.append(chunk_text)
            
            sources.append({
                'book': chunk['book'],
                'page': chunk['page'],
                'similarity': f"{chunk['similarity_score']:.3f}",
                'relevance': f"{chunk['relevance_to_question']:.3f}",
                'chunk_id': chunk['metadata'].get('chunk_id', '')
            })
            
            total_length += len(chunk_text)
            
            # Limitar contexto para mantener calidad
            if total_length > 3500:
                logger.warning(f"⚠️ Contexto optimizado: {total_length} caracteres (limitado para calidad)")
                break
        
        context = "\n".join(context_parts)
        
        # Calcular calidad basada en chunks filtrados
        if filtered_chunks:
            quality_score = sum(chunk['relevance_to_question'] for chunk in filtered_chunks) / len(filtered_chunks)
        else:
            quality_score = 0
        
        logger.info(f"📝 Contexto OPTIMIZADO: {len(filtered_chunks)}/{len(search_results)} chunks, {total_length} caracteres")
        logger.info(f"📊 Calidad mejorada: {quality_score:.3f}")
        
        return {
            'context': context,
            'sources': sources,
            'total_length': total_length,
            'quality_score': round(quality_score, 4)
        }

    def _calculate_question_relevance(self, question: str, chunk_text: str, base_score: float) -> float:
        """Calcula relevancia específica para la pregunta actual"""
        question_lower = question.lower()
        text_lower = chunk_text.lower()
        
        relevance = base_score  # Empezar con score semántico
        
        # Boost por términos específicos de la pregunta
        question_terms = self._extract_key_terms(question)
        
        for term in question_terms:
            if term in text_lower:
                if len(term) > 4:  # Términos más largos = más específicos
                    relevance += 0.15
                else:
                    relevance += 0.08
        
        # Boost especial para términos legales importantes
        legal_terms = ['nulidad', 'mandato', 'judicial', 'inscripción', 'resolución', 'artículo', 'ley']
        for term in legal_terms:
            if term in question_lower and term in text_lower:
                relevance += 0.20
        
        return min(relevance, 1.0)  # Capar en 1.0

    def _extract_key_terms(self, text: str) -> List[str]:
        """Extrae términos clave de la pregunta"""
        stop_words = {'qué', 'cómo', 'cuál', 'cuáles', 'por', 'para', 'sobre', 'con', 
                    'del', 'de', 'la', 'el', 'y', 'en', 'se', 'una', 'un', 'es', 'son', 'lo', 'que'}
        
        words = re.findall(r'\b\w+\b', text.lower())
        key_terms = [
            word for word in words 
            if word not in stop_words and len(word) > 2
        ]
        
        return list(set(key_terms))  # Términos únicos

    def _filter_relevant_chunks(self, question: str, chunks: List[Dict]) -> List[Dict]:
        """Filtra y prioriza los chunks más relevantes"""
        # Ordenar por relevancia a la pregunta
        sorted_chunks = sorted(chunks, key=lambda x: x['relevance_to_question'], reverse=True)
        
        # Filtrar chunks con baja relevancia
        filtered = [chunk for chunk in sorted_chunks if chunk['relevance_to_question'] > 0.3]
        
        # Si no hay chunks suficientemente relevantes, tomar los mejores 3
        if not filtered and sorted_chunks:
            filtered = sorted_chunks[:3]
        
        # Priorizar chunks que contengan términos específicos de la pregunta
        question_terms = self._extract_key_terms(question)
        prioritized_chunks = []
        
        for chunk in filtered:
            text_lower = chunk['text'].lower()
            term_matches = sum(1 for term in question_terms if term in text_lower)
            
            # Boost para chunks con múltiples coincidencias
            if term_matches >= 2:
                prioritized_chunks.insert(0, chunk)  # Al inicio
            else:
                prioritized_chunks.append(chunk)     # Al final
        
        logger.info(f"🎯 Filtrado: {len(prioritized_chunks)} chunks de {len(chunks)} originales")
        
        return prioritized_chunks

    def _generate_cache_key(self, question: str) -> str:
        """Genera clave de cache única."""
        return hashlib.md5(question.strip().lower().encode()).hexdigest()
    
    def _get_cached_response(self, cache_key: str) -> Optional[Dict]:
        """Obtiene respuesta de la cache."""
        cached = self._query_cache.get(cache_key)
        if cached and time.time() - cached.get('cache_timestamp', 0) < self.config['cache_ttl']:
            return cached
        return None
    
    def _cache_response(self, cache_key: str, response: Dict):
        """Almacena respuesta en cache."""
        response['cache_timestamp'] = time.time()
        self._query_cache[cache_key] = response

    # ------------------------------------------------------------------ #
    #  Métricas de caché — ISO 25010: Performance Efficiency              #
    # ------------------------------------------------------------------ #

    def _record_cache_hit(self, time_with_cache_s: float):
        m = self._cache_metrics
        m['hits'] += 1
        n = m['hits']
        m['avg_time_with_cache_s'] = (
            (m['avg_time_with_cache_s'] * (n - 1) + time_with_cache_s) / n
        )
        if m['avg_time_without_cache_s'] > 0:
            m['total_time_saved_s'] += max(
                0.0, m['avg_time_without_cache_s'] - time_with_cache_s
            )
        logger.info(
            "event=cache_hit hit_rate=%.1f%% time_with_cache=%.4fs "
            "avg_without_cache=%.4fs total_saved=%.2fs cache_entries=%d",
            self._get_hit_rate() * 100,
            time_with_cache_s,
            m['avg_time_without_cache_s'],
            m['total_time_saved_s'],
            len(self._query_cache),
        )

    def _record_cache_miss(self, time_without_cache_s: float):
        m = self._cache_metrics
        m['misses'] += 1
        n = m['misses']
        m['avg_time_without_cache_s'] = (
            (m['avg_time_without_cache_s'] * (n - 1) + time_without_cache_s) / n
        )
        logger.info(
            "event=cache_miss hit_rate=%.1f%% time_without_cache=%.4fs "
            "avg_without_cache=%.4fs cache_entries=%d",
            self._get_hit_rate() * 100,
            time_without_cache_s,
            m['avg_time_without_cache_s'],
            len(self._query_cache),
        )

    def _get_hit_rate(self) -> float:
        total = self._cache_metrics['hits'] + self._cache_metrics['misses']
        return self._cache_metrics['hits'] / total if total > 0 else 0.0

    def get_cache_metrics(self) -> Dict:
        """Métricas de caché para demostrar Performance Efficiency (ISO 25010)."""
        m = self._cache_metrics
        total = m['hits'] + m['misses']
        avg_with = m['avg_time_with_cache_s']
        avg_without = m['avg_time_without_cache_s']
        speedup = round(avg_without / avg_with, 1) if avg_with > 0 else None
        return {
            'iso25010_tactic': 'Performance Efficiency — Time Behaviour (response caching)',
            'hits': m['hits'],
            'misses': m['misses'],
            'total_requests': total,
            'hit_rate_pct': round(self._get_hit_rate() * 100, 1),
            'avg_time_with_cache_s': round(avg_with, 4),
            'avg_time_without_cache_s': round(avg_without, 4),
            'speedup_factor': speedup,
            'total_time_saved_s': round(m['total_time_saved_s'], 2),
            'cache_entries': len(self._query_cache),
            'cache_ttl_s': self.config['cache_ttl'],
            'cache_enabled': self.config['enable_cache'],
            'last_reset': m['last_reset'],
        }

    def _build_no_results_response(self, question: str, start_time: float) -> Dict:
        """Construye respuesta cuando no hay resultados."""
        answer = (
            f"{self.bot_name}: No encontré información específica sobre \"{question}\" "
            "en mis documentos. Puedes intentar reformular tu pregunta o verificar "
            "si los documentos relevantes han sido procesados correctamente."
        )
        
        return self._create_response(
            success=True,
            message=answer,
            data={
                'sources': [],
                'results_count': 0,
                'processing_time': time.time() - start_time,
                'from_cache': False
            }
        )
    
    def _build_error_response(self, question: str, error: Exception, start_time: float) -> Dict:
        """Construye respuesta de error."""
        error_msg = str(error).lower()
        
        if any(word in error_msg for word in ['connection', 'timeout', 'network']):
            answer = f"{self.bot_name}: Estoy teniendo problemas de conexión. Por favor, intenta nuevamente."
        else:
            answer = f"{self.bot_name}: Ocurrió un error procesando tu pregunta. Por favor, intenta con otra consulta."
        
        return self._create_response(
            success=False,
            message=answer,
            data={
                'sources': [],
                'processing_time': time.time() - start_time,
                'error_details': str(error)
            }
        )
    
    def _create_response(self, success: bool, message: str, data: Dict = None) -> Dict:
        """Crea respuesta estandarizada."""
        response = {
            'success': success,
            'message': message,
            'bot': self.bot_name,
            'timestamp': datetime.now().isoformat()
        }
        
        if data:
            response.update(data)
        
        return response

    def process_and_index_pdfs(self, strategy: str = None) -> Dict:
        start_time = time.time()
        pdf_files = self._get_available_pdfs()
        
        if not pdf_files:
            return self._create_response(
                success=False,
                message="No hay PDFs disponibles para procesar",
                data={'available_pdfs': 0}
            )
        
        logger.info("Iniciando procesamiento de %d PDFs", len(pdf_files))
        
        try:
            # Seleccionar estrategia basada en configuración
            processing_mode = strategy or self.config['processing_mode']
            
            if processing_mode == 'fast':
                results = self._process_pdfs_fast(pdf_files)
            elif processing_mode == 'thorough':
                results = self._process_pdfs_thorough(pdf_files)
            else:  # balanced
                results = self._process_pdfs_balanced(pdf_files)
            
            # Indexar chunks exitosos
            if results['successful_chunks']:
                indexing_result = self._index_chunks(results['successful_chunks'])
                results['indexing_result'] = indexing_result
                
                # Registrar en base de datos
                self._register_processing_results(results)
            
            # Actualizar estado del sistema
            self._update_system_state(results)
            
            # Construir respuesta final
            processing_time = time.time() - start_time
            response = self._create_response(
                success=True,
                message=f"Procesamiento completado: {results['processed_count']}/{len(pdf_files)} PDFs",
                data={
                    'processed_books': results['processed_count'],
                    'failed_books': results['failed_count'],
                    'total_chunks': len(results['successful_chunks']),
                    'processing_time': processing_time,
                    'processing_mode': processing_mode,
                    'details': results['details']
                }
            )
            
            logger.info("Procesamiento completado en %.2f segundos", processing_time)
            return response
            
        except Exception as e:
            logger.error("Error en procesamiento masivo: %s", e)
            return self._create_response(
                success=False,
                message=f"Error en procesamiento: {str(e)}",
                data={'error_details': str(e)}
            )
    
    def _get_available_pdfs(self) -> List[str]:
        """Obtiene lista de PDFs disponibles."""
        pdfs_dir = Config.PDFS_DIR
        if not os.path.exists(pdfs_dir):
            return []
        
        return [f for f in os.listdir(pdfs_dir) if f.lower().endswith('.pdf')]
    
    def _process_pdfs_balanced(self, pdf_files: List[str]) -> Dict:
        """
        Procesamiento balanceado - buen equilibrio entre velocidad y calidad.
        """
        successful_chunks = []
        successful_books = []
        details = []
        processed_count = 0
        failed_count = 0
        
        for pdf_file in pdf_files:
            try:
                pdf_path = os.path.join(Config.PDFS_DIR, pdf_file)
                
                # Procesar PDF
                chunks = self.pdf_processor.extract_text_with_structure(
                    pdf_path, 
                    self.config['chunk_strategy']
                )
                
                if chunks:
                    # Filtrar chunks por calidad
                    valid_chunks = self._filter_quality_chunks(chunks)
                    
                    successful_chunks.extend(valid_chunks)
                    successful_books.append({
                        'file_name': pdf_file,
                        'chunk_count': len(valid_chunks),
                        'original_chunks': len(chunks)
                    })
                    
                    details.append({
                        'book': pdf_file,
                        'status': 'success',
                        'chunks_original': len(chunks),
                        'chunks_valid': len(valid_chunks),
                        'chunk_quality_ratio': len(valid_chunks) / len(chunks) if chunks else 0
                    })
                    
                    processed_count += 1
                    logger.debug("PDF %s procesado: %d chunks válidos", pdf_file, len(valid_chunks))
                    
                else:
                    failed_count += 1
                    details.append({
                        'book': pdf_file,
                        'status': 'failed',
                        'error': 'No se extrajeron chunks'
                    })
                    logger.warning("No se extrajeron chunks de %s", pdf_file)
                    
            except Exception as e:
                failed_count += 1
                details.append({
                    'book': pdf_file,
                    'status': 'failed',
                    'error': str(e)
                })
                logger.error("Error procesando %s: %s", pdf_file, e)
        
        return {
            'successful_chunks': successful_chunks,
            'successful_books': successful_books,
            'processed_count': processed_count,
            'failed_count': failed_count,
            'details': details
        }
    
    def _filter_quality_chunks(self, chunks: List[Dict]) -> List[Dict]:
        """Filtra chunks por criterios de calidad básicos."""
        valid_chunks = []
        
        for chunk in chunks:
            # Validaciones básicas pero efectivas
            text = chunk.get('text', '').strip()
            
            if (len(text) >= 50 and  # Longitud mínima
                chunk.get('word_count', 0) >= 10 and  # Mínimo de palabras
                any(key in chunk for key in ['book', 'page']) and  # Metadatos básicos
                chunk.get('quality_score', 0.5) >= self.config['min_chunk_quality']):
                
                valid_chunks.append(chunk)
        
        return valid_chunks
    
    def _index_chunks(self, chunks: List[Dict]) -> Dict:
        """Indexa chunks en ChromaDB de manera robusta."""
        if not chunks:
            return {'success': False, 'message': 'No chunks para indexar'}
        
        try:
            # Dividir en lotes manejables
            batch_size = 50
            total_indexed = 0
            
            for i in range(0, len(chunks), batch_size):
                batch = chunks[i:i + batch_size]
                result = self.chroma_manager.store_documents(batch)
                
                if result.get('success'):
                    total_indexed += len(batch)
                    logger.debug("Lote %d indexado: %d chunks", i//batch_size + 1, len(batch))
                else:
                    logger.warning("Error indexando lote %d", i//batch_size + 1)
            
            return {
                'success': True,
                'total_chunks': len(chunks),
                'indexed_chunks': total_indexed,
                'batches_processed': (len(chunks) + batch_size - 1) // batch_size
            }
            
        except Exception as e:
            logger.error("Error en indexado: %s", e)
            return {'success': False, 'error': str(e)}
    
    def _update_system_state(self, results: Dict):
        """Actualiza el estado del sistema."""
        self._system_state['total_books_processed'] += results['processed_count']
        self._system_state['total_chunks_indexed'] += len(results['successful_chunks'])
    
    def get_system_status(self) -> Dict:
        """Obtiene estado completo del sistema con manejo robusto de errores."""
        try:
            # Obtener estadísticas de ChromaDB
            chroma_stats = self.chroma_manager.get_collection_stats()
            
            # Obtener estadísticas de base de datos
            try:
                db_stats = self.db_manager.get_book_stats()
            except Exception as db_error:
                logger.warning(f"⚠️ Error obteniendo stats de BD: {db_error}")
                db_stats = {'error': str(db_error)}
            
            # Construir estado del sistema
            system_status = {
                'system': {
                    'status': 'active',
                    'total_queries': self._system_state['total_queries'],
                    'successful_queries': self._system_state['successful_queries'],
                    'books_processed': self._system_state['total_books_processed'],
                    'chunks_indexed': self._system_state['total_chunks_indexed'],
                    'last_activity': self._system_state['last_activity'],
                    'bot_name': self.bot_name
                },
                'chroma_db': chroma_stats,
                'database': db_stats,
                'config': {
                    'processing_mode': self.config['processing_mode'],
                    'chunk_strategy': self.config['chunk_strategy'],
                    'cache_enabled': self.config['enable_cache']
                },
                'cache_performance': self.get_cache_metrics(),
            }
            
            return self._create_response(
                success=True,
                message="Estado del sistema obtenido correctamente",
                data=system_status
            )
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo estado del sistema: {e}")
            return self._create_response(
                success=False,
                message="Error obteniendo estado del sistema",
                data={'error': str(e)}
            )
    
    def clear_cache(self):
        """Limpia las entradas de caché. Las métricas acumuladas se conservan."""
        entries = len(self._query_cache)
        self._query_cache.clear()
        logger.info(
            "event=cache_cleared entries_removed=%d hits=%d misses=%d hit_rate=%.1f%%",
            entries,
            self._cache_metrics['hits'],
            self._cache_metrics['misses'],
            self._get_hit_rate() * 100,
        )
    
    def reset_system(self):
        """Reinicia el sistema (para testing)."""
        self._system_state = {
            'total_queries': 0,
            'successful_queries': 0,
            'total_books_processed': 0,
            'total_chunks_indexed': 0,
            'last_activity': datetime.now().isoformat()
        }
        self.clear_cache()
        logger.info("Sistema reiniciado")