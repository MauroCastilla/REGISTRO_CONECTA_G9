# src/chroma_manager.py (VERSIÓN DEFINITIVA CORREGIDA)
import chromadb
from typing import List, Dict, Optional, Any
import logging
import hashlib
import time
import random
from config import Config
from .embedding_service import EmbeddingService

logger = logging.getLogger(__name__)

class ChromaManager:
    """Gestor de ChromaDB optimizado con manejo robusto de errores"""
    
    def __init__(self):
        try:
            self.client = chromadb.PersistentClient(path=Config.CHROMA_DIR)
            self.collection = self.client.get_or_create_collection(
                name="sunarp_documents",
                metadata={"description": "Documentos SUNARP procesados"}
            )
            self.embedding_service = EmbeddingService()
            logger.info("✅ ChromaDB inicializado correctamente")
        except Exception as e:
            logger.error(f"❌ Error inicializando ChromaDB: {e}")
            raise
    
    def store_documents(self, documents: List[Dict]) -> Dict:
        """Almacena documentos con manejo robusto de duplicados."""
        if not documents:
            return {'success': False, 'message': 'No documents to store'}
        
        try:
            # Preparar datos para ChromaDB
            texts = []
            metadatas = []
            ids = []
            
            # Verificar y limpiar IDs duplicados
            seen_ids = set()
            unique_documents = []
            
            for doc in documents:
                chunk_id = doc.get('chunk_id', '')
                
                # Si no tiene ID, generar uno
                if not chunk_id:
                    chunk_id = self._generate_document_id(doc)
                    doc['chunk_id'] = chunk_id
                
                # Si el ID ya existe, generar uno nuevo
                if chunk_id in seen_ids:
                    chunk_id = self._generate_unique_document_id(doc)
                    doc['chunk_id'] = chunk_id
                
                if chunk_id not in seen_ids:
                    seen_ids.add(chunk_id)
                    unique_documents.append(doc)
            
            logger.info(f"📦 Almacenando {len(unique_documents)} documentos únicos de {len(documents)} originales")
            
            for doc in unique_documents:
                texts.append(doc['text'])
                metadatas.append({
                    'book': doc.get('book', 'Unknown'),
                    'page': doc.get('page', 'N/A'),
                    'chunk_id': doc.get('chunk_id', ''),
                    'type': doc.get('type', 'unknown'),
                    'word_count': doc.get('word_count', 0),
                    'quality_score': doc.get('quality_score', 0.5),
                    'chunk_size_category': doc.get('chunk_size_category', 'unknown')
                })
                ids.append(doc['chunk_id'])
            
            # Almacenar en ChromaDB
            self.collection.add(
                documents=texts,
                metadatas=metadatas,
                ids=ids
            )
            
            logger.info(f"✅ {len(unique_documents)} documentos almacenados en ChromaDB")
            return {
                'success': True,
                'documents_stored': len(unique_documents),
                'duplicates_removed': len(documents) - len(unique_documents),
                'total_original': len(documents)
            }
            
        except Exception as e:
            logger.error(f"❌ Error almacenando documentos: {e}")
            return {'success': False, 'error': str(e)}
    
    def search_documents(self, query: str, top_k: int = 5) -> List[Dict]:
        """Busca documentos similares usando embeddings."""
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=top_k,
                include=['documents', 'metadatas', 'distances']
            )
            
            documents = []
            if results['documents'] and results['documents'][0]:
                for i, (doc, metadata, distance) in enumerate(zip(
                    results['documents'][0],
                    results['metadatas'][0],
                    results['distances'][0]
                )):
                    # Convertir distancia a similitud (1 - distancia normalizada)
                    similarity_score = max(0, 1 - (distance / 2.0))
                    
                    documents.append({
                        'text': doc,
                        'metadata': metadata,
                        'similarity_score': round(similarity_score, 4),
                        'distance': round(distance, 4),
                        'rank': i + 1
                    })
            
            return documents
            
        except Exception as e:
            logger.error(f"❌ Error buscando documentos: {e}")
            return []
    
    def get_collection_stats(self) -> Dict[str, Any]:
        """Obtiene estadísticas completas y robustas de la colección - CORREGIDO"""
        try:
            count = self.collection.count()
            
            # Obtener algunos documentos de muestra para análisis
            sample_results = self.collection.peek(limit=min(10, count))
            
            # Analizar metadatos de muestra - MANEJO SEGURO
            books = set()
            chunk_types = set()
            
            # Manejar correctamente la estructura de sample_results
            metadatas = sample_results.get('metadatas', [])
            
            if metadatas and isinstance(metadatas, list):
                for metadata in metadatas:
                    if isinstance(metadata, dict):
                        book = metadata.get('book')
                        if book:
                            books.add(book)
                        
                        chunk_type = metadata.get('type')
                        if chunk_type:
                            chunk_types.add(chunk_type)
            
            stats = {
                'total_documents': count,
                'unique_books': len(books),
                'books_list': list(books)[:5] if books else [],
                'chunk_types': list(chunk_types) if chunk_types else [],
                'status': 'active',
                'collection_name': 'sunarp_documents'
            }
            
            logger.debug(f"📊 Estadísticas de ChromaDB: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo estadísticas de ChromaDB: {e}")
            return {
                'total_documents': 0,
                'unique_books': 0,
                'books_list': [],
                'chunk_types': [],
                'status': 'error',
                'error': str(e),
                'collection_name': 'sunarp_documents'
            }
    
    def list_books(self) -> List[Dict]:
        """Retorna libros únicos indexados en ChromaDB con conteo de chunks por libro."""
        try:
            all_docs = self.collection.get(include=["metadatas"])
            counts: Dict[str, int] = {}
            for meta in (all_docs.get("metadatas") or []):
                if isinstance(meta, dict):
                    book = meta.get("book")
                    if book:
                        counts[book] = counts.get(book, 0) + 1
            return [{"book_name": name, "chunks": n} for name, n in sorted(counts.items())]
        except Exception as e:
            logger.error(f"❌ Error listando libros desde ChromaDB: {e}")
            return []

    def delete_collection(self) -> Dict:
        """Elimina la colección completa (para testing/reset)."""
        try:
            self.client.delete_collection("sunarp_documents")
            logger.warning("🗑️ Colección ChromaDB eliminada")
            return {'success': True, 'message': 'Collection deleted'}
        except Exception as e:
            logger.error(f"❌ Error eliminando colección: {e}")
            return {'success': False, 'error': str(e)}
    
    def clear_collection(self) -> Dict:
        """Limpia todos los documentos de la colección."""
        try:
            # Obtener todos los IDs y eliminarlos
            all_docs = self.collection.get()
            if all_docs['ids']:
                self.collection.delete(ids=all_docs['ids'])
                logger.info(f"🧹 {len(all_docs['ids'])} documentos eliminados de ChromaDB")
                return {'success': True, 'documents_deleted': len(all_docs['ids'])}
            else:
                return {'success': True, 'message': 'Collection already empty'}
        except Exception as e:
            logger.error(f"❌ Error limpiando colección: {e}")
            return {'success': False, 'error': str(e)}
    
    def _generate_document_id(self, doc: Dict) -> str:
        """Genera ID único para documento."""
        book = doc.get('book', 'unknown')
        page = doc.get('page', 0)
        text_snippet = doc.get('text', '')[:50]
        
        # Generar hash único
        unique_string = f"{book}_{page}_{text_snippet}_{time.time_ns()}"
        content_hash = hashlib.md5(unique_string.encode()).hexdigest()[:12]
        
        return f"{content_hash}_{book}_p{page}"

    def _generate_unique_document_id(self, doc: Dict) -> str:
        """Genera ID único cuando se detecta duplicado."""
        book = doc.get('book', 'unknown')
        page = doc.get('page', 0)
        text_snippet = doc.get('text', '')[:30]
        
        # Hash más único con random y timestamp de nanosegundos
        unique_string = f"{book}_{page}_{text_snippet}_{time.time_ns()}_{random.randint(1000, 9999)}"
        content_hash = hashlib.md5(unique_string.encode()).hexdigest()[:16]
        
        return f"{content_hash}_{book}_p{page}"
    
    def _generate_book_id(self, book_name: str) -> str:
        """Genera ID único para libro"""
        return hashlib.md5(book_name.encode()).hexdigest()[:8]
    
    def health_check(self) -> Dict:
        """Verifica el estado de salud de ChromaDB."""
        try:
            count = self.collection.count()
            return {
                'status': 'healthy',
                'documents_count': count,
                'collection_name': 'sunarp_documents',
                'timestamp': time.time()
            }
        except Exception as e:
            return {
                'status': 'unhealthy',
                'error': str(e),
                'timestamp': time.time()
            }