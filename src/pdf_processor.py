# src/pdf_processor.py
import PyPDF2
import pdfplumber
from typing import List, Dict, Optional, Tuple
import os
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from .text_processor import TextProcessor

logger = logging.getLogger(__name__)

class PDFProcessor:
    
    def __init__(self, config: Optional[Dict] = None):
        # Configuración optimizada para diferentes tipos de PDF
        self.config = {
            'max_workers': 3,
            'chunk_strategy': 'adaptive',  # adaptive, semantic, hybrid, fast
            'fallback_enabled': True,
            'quality_metrics': True,
            'extraction_method': 'auto',  # auto, pdfplumber_primary, pypdf2_primary
            'min_text_length': 50,  # Mínimo de texto para considerar página válida
            'processing_timeout': 300,  # segundos por PDF
        }
        
        if config:
            self.config.update(config)
        
        self.text_processor = TextProcessor()
        self.pdfs_dir = "./data/pdfs"
        os.makedirs(self.pdfs_dir, exist_ok=True)
        
        # Métricas de rendimiento
        self._performance_metrics = {
            'pdfs_processed': 0,
            'pages_processed': 0,
            'total_chunks_created': 0,
            'avg_processing_time': 0,
            'extraction_methods_used': {'pdfplumber': 0, 'pypdf2': 0, 'hybrid': 0}
        }
    
    def extract_text_with_structure(self, pdf_path: str, strategy: str = None) -> List[Dict]:

        chunk_strategy = strategy or self.config['chunk_strategy']
        book_name = os.path.basename(pdf_path)
        
        logger.info(f"📄 Procesando {book_name} con estrategia '{chunk_strategy}'")
        
        try:
            # Análisis preliminar del PDF
            pdf_analysis = self._analyze_pdf_structure(pdf_path)
            
            # Seleccionar estrategia de extracción basada en el análisis
            extraction_method = self._select_extraction_method(pdf_analysis)
            
            # Extraer contenido usando el método seleccionado
            if extraction_method == 'pdfplumber_primary':
                chunks = self._extract_with_pdfplumber_optimized(pdf_path, chunk_strategy, pdf_analysis)
            elif extraction_method == 'pypdf2_primary':
                chunks = self._extract_with_pypdf2_optimized(pdf_path, chunk_strategy, pdf_analysis)
            else:  # hybrid
                chunks = self._extract_hybrid_optimized(pdf_path, chunk_strategy, pdf_analysis)
            
            # Actualizar métricas
            self._update_metrics(len(chunks), extraction_method)
            
            logger.info(f"✅ {book_name}: {len(chunks)} chunks creados usando {extraction_method}")
            return chunks
            
        except Exception as e:
            logger.error(f"❌ Error crítico procesando {book_name}: {e}")
            if self.config['fallback_enabled']:
                return self._emergency_fallback(pdf_path, chunk_strategy)
            return []
    
    def _analyze_pdf_structure(self, pdf_path: str) -> Dict:
        """
        Analiza la estructura del PDF para determinar la mejor estrategia de extracción.
        """
        analysis = {
            'total_pages': 0,
            'has_text': False,
            'text_density': 'unknown',  # low, medium, high
            'layout_complexity': 'unknown',  # simple, complex
            'extraction_recommendation': 'auto'
        }
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                analysis['total_pages'] = len(pdf.pages)
                
                # Muestreo de páginas para análisis
                sample_pages = self._get_sample_pages(len(pdf.pages))
                text_samples = []
                
                for page_num in sample_pages:
                    if page_num < len(pdf.pages):
                        page = pdf.pages[page_num]
                        text = page.extract_text() or ""
                        text_samples.append(text)
                        
                        # Análisis de layout
                        if page.chars and len(page.chars) > 100:
                            analysis['layout_complexity'] = 'complex'
                
                # Análisis de densidad de texto
                if text_samples:
                    analysis['has_text'] = any(len(text.strip()) > self.config['min_text_length'] for text in text_samples)
                    avg_text_length = sum(len(text) for text in text_samples) / len(text_samples)
                    
                    if avg_text_length > 2000:
                        analysis['text_density'] = 'high'
                    elif avg_text_length > 500:
                        analysis['text_density'] = 'medium'
                    else:
                        analysis['text_density'] = 'low'
                
                # Recomendación basada en el análisis
                if analysis['layout_complexity'] == 'complex' and analysis['has_text']:
                    analysis['extraction_recommendation'] = 'pdfplumber_primary'
                elif analysis['has_text'] and analysis['text_density'] == 'high':
                    analysis['extraction_recommendation'] = 'pdfplumber_primary'
                else:
                    analysis['extraction_recommendation'] = 'hybrid'
                    
        except Exception as e:
            logger.warning(f"⚠️ Análisis de PDF falló: {e}. Usando configuración por defecto.")
            analysis['extraction_recommendation'] = 'hybrid'
        
        return analysis
    
    def _select_extraction_method(self, analysis: Dict) -> str:
        """Selecciona el método de extracción basado en el análisis."""
        if self.config['extraction_method'] != 'auto':
            return self.config['extraction_method']
        
        return analysis.get('extraction_recommendation', 'hybrid')
    
    def _extract_with_pdfplumber_optimized(self, pdf_path: str, chunk_strategy: str, pdf_analysis: Dict) -> List[Dict]:
        """Extracción optimizada con pdfplumber con la nueva lógica de chunking mejorada."""
        chunks = []
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                total_pages = len(pdf.pages)
                
                for page_num in range(total_pages):
                    page = pdf.pages[page_num]
                    
                    # Extraer texto con estrategia basada en el análisis
                    page_text = self._extract_page_text_advanced(page, pdf_analysis)
                    
                    if not page_text or not page_text.strip():
                        continue
                    
                    # Procesar la página con la nueva lógica MEJORADA
                    page_chunks = self._process_page_with_improved_chunking(
                        page_text, 
                        pdf_path, 
                        page_num + 1, 
                        chunk_strategy
                    )
                    
                    chunks.extend(page_chunks)
                    
            return chunks
            
        except Exception as e:
            logger.error(f"Error en extracción pdfplumber: {e}")
            return []
    
    def _process_text_with_strategy_compatible(self, text: str, book: str, page: int, strategy: str) -> List[Dict]:
        """Procesa texto con la estrategia seleccionada - VERSIÓN COMPATIBLE"""
        # SIMPLIFICADO: Usar siempre el método principal del nuevo TextProcessor
        return self.text_processor.create_semantic_chunks(text, book, page)
    
    def _process_page_with_improved_chunking(self, page_text: str, pdf_path: str, page_num: int, strategy: str) -> List[Dict]:
        """Procesa una página con la nueva lógica de chunking mejorada."""
        book_name = os.path.basename(pdf_path)
        
        # Usar el TextProcessor mejorado
        processor = TextProcessor(self.config)
        
        if strategy == 'semantic':
            return processor.create_semantic_chunks(page_text, book_name, page_num)
        else:
            # Para otras estrategias, usar el método por defecto
            return processor.create_semantic_chunks(page_text, book_name, page_num)
    
    def _extract_page_text_advanced(self, page, analysis: Dict) -> str:
        """Extracción avanzada de texto de página."""
        text = ""
        
        try:
            # Estrategia primaria
            text = page.extract_text() or ""
            
            # Si hay poco texto, intentar estrategias alternativas
            if len(text.strip()) < self.config['min_text_length']:
                # Intentar extracción con layout preservado
                text = page.extract_text(layout=True) or text
                
                # Si aún hay poco texto, extraer por palabras/character
                if len(text.strip()) < self.config['min_text_length'] and page.chars:
                    words = [char['text'] for char in page.chars if char.get('text')]
                    text = ' '.join(words)
                    
        except Exception as e:
            logger.debug(f"Extracción avanzada falló: {e}")
        
        return text
    
    def _extract_with_pypdf2_optimized(self, pdf_path: str, strategy: str, analysis: Dict) -> List[Dict]:
        """Extracción optimizada con PyPDF2 como método primario."""
        chunks = []
        book_name = os.path.basename(pdf_path)
        
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                
                for page_num in range(len(pdf_reader.pages)):
                    page = pdf_reader.pages[page_num]
                    text = page.extract_text() or ""
                    
                    if text and len(text.strip()) >= self.config['min_text_length']:
                        # ✅ USAR EL NUEVO TEXT PROCESSOR MEJORADO
                        page_chunks = self.text_processor.create_semantic_chunks(text, book_name, page_num + 1)
                        chunks.extend(page_chunks)
                        
        except Exception as e:
            logger.error(f"❌ Error con PyPDF2 en {book_name}: {e}")
            # Fallback a pdfplumber
            if self.config['fallback_enabled']:
                return self._extract_with_pdfplumber_optimized(pdf_path, strategy, analysis)
        
        return chunks

    def _extract_hybrid_optimized(self, pdf_path: str, strategy: str, analysis: Dict) -> List[Dict]:
        """
        Estrategia híbrida que combina lo mejor de ambos métodos.
        """
        chunks = []
        book_name = os.path.basename(pdf_path)
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    try:
                        # Primero intentar con pdfplumber
                        text = self._extract_page_text_advanced(page, analysis)
                        
                        if not text or len(text.strip()) < self.config['min_text_length']:
                            # Fallback a PyPDF2 para esta página
                            text = self._extract_with_pypdf2_page(pdf_path, page_num)
                        
                        if text and len(text.strip()) >= self.config['min_text_length']:
                            # ✅ USAR EL NUEVO TEXT PROCESSOR MEJORADO
                            page_chunks = self.text_processor.create_semantic_chunks(text, book_name, page_num)
                            chunks.extend(page_chunks)
                            
                    except Exception as e:
                        logger.warning(f"⚠️ Error en página {page_num}, usando fallback: {e}")
                        fallback_chunks = self._page_fallback_compatible(pdf_path, page_num, book_name, strategy)
                        chunks.extend(fallback_chunks)
                        
        except Exception as e:
            logger.error(f"❌ Error en estrategia híbrida: {e}")
            return self._extract_with_pypdf2_optimized(pdf_path, strategy, analysis)
        
        return chunks
    
    def _extract_with_pypdf2_page(self, pdf_path: str, page_num: int) -> str:
        """Extrae texto de una página específica usando PyPDF2."""
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                if page_num - 1 < len(pdf_reader.pages):
                    page = pdf_reader.pages[page_num - 1]
                    return page.extract_text() or ""
        except Exception:
            pass
        return ""
    
    def _page_fallback_compatible(self, pdf_path: str, page_num: int, book_name: str, strategy: str) -> List[Dict]:
        """Fallback compatible para páginas problemáticas."""
        try:
            text = self._extract_with_pypdf2_page(pdf_path, page_num)
            if text and len(text.strip()) >= self.config['min_text_length']:
                return self.text_processor.create_semantic_chunks(text, book_name, page_num)
        except Exception as e:
            logger.debug(f"Fallback de página {page_num} también falló: {e}")
        
        return []
    
    def _emergency_fallback(self, pdf_path: str, strategy: str) -> List[Dict]:
        """Fallback de emergencia cuando todo lo demás falla."""
        logger.warning(f"🚨 Usando fallback de emergencia para {pdf_path}")
        
        try:
            chunks = self._extract_with_pypdf2_optimized(
                pdf_path, strategy, {'extraction_recommendation': 'pypdf2_primary'}
            )
            if chunks:
                return chunks
        except Exception:
            pass
        
        # Último recurso: extracción básica
        return self._basic_text_extraction(pdf_path)
    
    def _basic_text_extraction(self, pdf_path: str) -> List[Dict]:
        """Extracción de texto básica como último recurso."""
        book_name = os.path.basename(pdf_path)
        all_text = []
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    text = page.extract_text_simple() if hasattr(page, 'extract_text_simple') else page.extract_text()
                    if text:
                        all_text.append(f"Página {page_num}: {text}")
        except Exception:
            pass
        
        if all_text:
            full_text = " ".join(all_text)
            return [self._create_basic_chunk(full_text, book_name, 1)]
        
        return []
    
    def _create_basic_chunk(self, text: str, book: str, page: int) -> Dict:
        """Crea un chunk básico con ID único."""
        unique_id = self._generate_unique_chunk_id(book, page, 0, text)
        
        return {
            'text': text,
            'book': book,
            'page': page,
            'chunk_id': unique_id,
            'type': 'emergency_chunk',
            'word_count': len(text.split()),
            'sentence_count': 1,
            'chunk_size_category': 'unknown',
            'quality_score': 0.1
        }
    
    def _get_sample_pages(self, total_pages: int) -> List[int]:
        """Selecciona páginas de muestra para análisis."""
        if total_pages <= 5:
            return list(range(total_pages))
        
        # Muestreo estratégico: primera, última, y algunas del medio
        sample = [0, total_pages - 1]  # Primera y última
        if total_pages > 2:
            sample.append(total_pages // 2)  # Página central
        if total_pages > 5:
            sample.extend([total_pages // 4, 3 * total_pages // 4])  # Cuartiles
        
        return sorted(set(sample))
    
    def _update_metrics(self, chunks_count: int, method: str):
        """Actualiza las métricas de rendimiento."""
        self._performance_metrics['total_chunks_created'] += chunks_count
        self._performance_metrics['pdfs_processed'] += 1
        
        if 'pdfplumber' in method:
            self._performance_metrics['extraction_methods_used']['pdfplumber'] += 1
        elif 'pypdf2' in method:
            self._performance_metrics['extraction_methods_used']['pypdf2'] += 1
        else:
            self._performance_metrics['extraction_methods_used']['hybrid'] += 1
    
    def process_uploaded_pdf(self, pdf_file, strategy: str = None) -> List[Dict]:
        """Procesa un PDF subido via formulario con estrategia seleccionable."""
        filename = pdf_file.filename
        file_path = os.path.join(self.pdfs_dir, filename)
        
        # Guardar archivo
        pdf_file.save(file_path)
        
        # Extraer texto con estrategia seleccionada
        chunks = self.extract_text_with_structure(file_path, strategy)
        
        # Log de métricas de calidad si está habilitado
        if self.config['quality_metrics']:
            quality_metrics = self.text_processor.get_quality_metrics()
            logger.info(f"📈 Métricas de calidad para {filename}: {quality_metrics}")
        
        return chunks
    
    def get_uploaded_pdfs(self) -> List[str]:
        """Obtiene lista de PDFs subidos."""
        if not os.path.exists(self.pdfs_dir):
            return []
        
        return [f for f in os.listdir(self.pdfs_dir) if f.lower().endswith('.pdf')]
    
    def get_performance_metrics(self) -> Dict:
        """Retorna métricas de rendimiento del procesador."""
        return self._performance_metrics.copy()
    
    def _generate_unique_chunk_id(self, book: str, page: int, chunk_num: int, text: str) -> str:
        """Genera ID único para chunk usando hash del contenido."""
        import hashlib
        import time
        
        # Usar contenido + timestamp para garantizar unicidad
        content_snippet = text[:100] if text else ""
        unique_string = f"{book}_{page}_{chunk_num}_{content_snippet}_{time.time_ns()}"
        content_hash = hashlib.md5(unique_string.encode()).hexdigest()[:12]
        
        return f"{content_hash}_{book}_p{page}_c{chunk_num}"
    
    def reset_metrics(self):
        """Reinicia las métricas de rendimiento."""
        self._performance_metrics = {
            'pdfs_processed': 0,
            'pages_processed': 0,
            'total_chunks_created': 0,
            'avg_processing_time': 0,
            'extraction_methods_used': {'pdfplumber': 0, 'pypdf2': 0, 'hybrid': 0}
        }
        self.text_processor.reset_metrics()