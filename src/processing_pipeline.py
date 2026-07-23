# src/processing_pipeline.py
import os
import time
from typing import Dict, List
from .pdf_processor import PDFProcessor
from .chroma_manager import ChromaManager  # Cambiado de EmbeddingEngine
from .database_manager import DatabaseManager
from config import Config

class ProcessingPipeline:
    def __init__(self):
        self.pdf_processor = PDFProcessor()
        self.chroma_manager = ChromaManager()
        self.db_manager = DatabaseManager()
        
    
    def process_single_book(self, pdf_path: str) -> Dict:
        """Procesa un solo libro completo"""
        book_name = os.path.basename(pdf_path)
        print(f"🚀 Procesando libro: {book_name}")
        
        start_time = time.time()
        
        # 1. Extraer texto y crear chunks
        print("📖 Extrayendo texto y creando chunks...")
        chunks = self.pdf_processor.extract_text_with_structure(pdf_path)
        
        if not chunks:
            return {"error": f"No se pudieron extraer chunks de {book_name}"}
        
        # 2. Analizar calidad de chunks
        analysis = self.chunk_analyzer.analyze_chunk_quality(chunks)
        
        # 3. Generar embeddings y almacenar
        print("🧠 Generando embeddings...")
        store_result = self.chroma_manager.store_documents(chunks)
        
        # 4. Registrar libro en base de datos
        book_data = {
            'book_id': self.chroma_manager._generate_book_id(book_name),
            'book_name': book_name,
            'file_path': pdf_path,
            'total_pages': len(set(chunk['page'] for chunk in chunks)),
            'total_chunks': len(chunks),
            'status': 'processed'
        }
        self.db_manager.register_book(book_data)
        
        processing_time = time.time() - start_time
        
        return {
            'book_name': book_name,
            'processing_time_seconds': round(processing_time, 2),
            'chunks_analysis': analysis,
            'book_data': book_data,
            'storage_result': store_result  # Agregado
        }
    
    def process_all_books(self) -> Dict:
        """Procesa todos los libros en el directorio PDFs"""
        pdf_files = self.pdf_processor.get_uploaded_pdfs()
        results = {
            'total_books': len(pdf_files),
            'processed_books': 0,
            'failed_books': 0,
            'details': []
        }
        
        for pdf_file in pdf_files:
            try:
                pdf_path = os.path.join(Config.PDFS_DIR, pdf_file)
                result = self.process_single_book(pdf_path)
                
                if 'error' in result:
                    results['failed_books'] += 1
                    print(f"❌ Error procesando {pdf_file}: {result['error']}")
                else:
                    results['processed_books'] += 1
                    print(f"✅ Procesado: {pdf_file}")
                
                results['details'].append(result)
                
            except Exception as e:
                results['failed_books'] += 1
                print(f"❌ Error crítico con {pdf_file}: {e}")
                results['details'].append({'book_name': pdf_file, 'error': str(e)})
        
        # Actualizar estadísticas globales
        stats = self.db_manager.get_book_stats()
        results['global_stats'] = stats
        
        return results
    
    def get_system_status(self) -> Dict:
        """Obtiene el estado completo del sistema"""
        chroma_stats = self.chroma_manager.get_collection_stats()  # Cambiado
        db_stats = self.db_manager.get_book_stats()
        books_list = self.db_manager.get_books_list()
        
        return {
            'chroma_db': chroma_stats,
            'database': db_stats,
            'books': books_list[:10],
            'total_books_processed': db_stats.get('total_books', 0)  # CORREGIDO
        }