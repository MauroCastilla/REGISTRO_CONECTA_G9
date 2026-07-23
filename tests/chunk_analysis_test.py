# tests/chunk_analysis_test.py
import os
import sys
import json
from datetime import datetime
from typing import Dict, List, Any

# Agregar el directorio src al path
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
src_dir = os.path.join(parent_dir, 'src')
sys.path.insert(0, src_dir)

try:
    from rag_system import RAGSystem
    from pdf_processor import PDFProcessor
    from chroma_manager import ChromaManager
    from config import Config
except ImportError as e:
    print(f"❌ Error importando módulos: {e}")
    print("💡 Asegúrate de que:")
    print("   - Estás en el directorio correcto")
    print("   - Los módulos existen en src/")
    print("   - Tienes las dependencias instaladas")
    sys.exit(1)

class ChunkAnalysisTest:
    """
    Test completo para analizar la segmentación de PDFs y chunks almacenados.
    Versión sin pandas.
    """
    
    def __init__(self):
        self.rag_system = RAGSystem()
        self.pdf_processor = PDFProcessor()
        self.chroma_manager = ChromaManager()
        self.test_results = {}
        
    def run_complete_analysis(self, pdf_path: str = None):
        """
        Ejecuta análisis completo del sistema.
        """
        print("🔍 INICIANDO ANÁLISIS COMPLETO DEL SISTEMA RAG")
        print("=" * 60)
        
        self.test_results = {
            'timestamp': datetime.now().isoformat(),
            'system_status': {},
            'chroma_analysis': {},
            'pdf_analysis': {},
            'chunk_analysis': {},
            'quality_metrics': {}
        }
        
        # 1. Estado del sistema
        self.analyze_system_status()
        
        # 2. Análisis de ChromaDB
        self.analyze_chromadb()
        
        # 3. Análisis de PDFs disponibles
        self.analyze_available_pdfs()
        
        # 4. Análisis de chunks específico si se proporciona PDF
        if pdf_path and os.path.exists(pdf_path):
            self.analyze_pdf_chunking(pdf_path)
        
        # 5. Métricas de calidad
        self.analyze_quality_metrics()
        
        # 6. Generar reporte
        self.generate_report()
        
        return self.test_results
    
    def analyze_system_status(self):
        """Analiza el estado general del sistema."""
        print("\n1. 📊 ESTADO DEL SISTEMA")
        print("-" * 30)
        
        try:
            status = self.rag_system.get_system_status()
            self.test_results['system_status'] = status
            
            chroma_stats = status.get('chroma_db', {})
            db_stats = status.get('database', {})
            
            print(f"✅ Sistema RAG: {status.get('status', 'Unknown')}")
            print(f"📁 ChromaDB - Documentos: {chroma_stats.get('total_documents', 0)}")
            print(f"📁 ChromaDB - Colección: {chroma_stats.get('collection_name', 'N/A')}")
            print(f"📊 Base de datos - Libros: {db_stats.get('total_books', 0)}")
            print(f"🤖 Bot: {status.get('bot_name', 'N/A')}")
            
        except Exception as e:
            print(f"❌ Error obteniendo estado del sistema: {e}")
            self.test_results['system_status']['error'] = str(e)
    
    def analyze_chromadb(self):
        """Analiza el contenido de ChromaDB en detalle."""
        print("\n2. 🗃️ ANÁLISIS DE CHROMADB")
        print("-" * 30)
        
        try:
            stats = self.chroma_manager.get_collection_stats()
            self.test_results['chroma_analysis']['stats'] = stats
            
            print(f"📈 Total documentos: {stats.get('total_documents', 0)}")
            print(f"📏 Dimensión embeddings: {stats.get('embedding_dimension', 'N/A')}")
            
            sample_docs = self.get_sample_documents(limit=10)
            self.test_results['chroma_analysis']['sample_documents'] = sample_docs
            
            if sample_docs:
                print(f"📋 Muestra de {len(sample_docs)} documentos:")
                
                books_analysis = {}
                for doc in sample_docs:
                    book_name = doc['metadata'].get('book', 'Unknown')
                    if book_name not in books_analysis:
                        books_analysis[book_name] = {
                            'count': 0,
                            'pages': set(),
                            'chunk_types': set()
                        }
                    books_analysis[book_name]['count'] += 1
                    books_analysis[book_name]['pages'].add(doc['metadata'].get('page', 'N/A'))
                    books_analysis[book_name]['chunk_types'].add(doc['metadata'].get('type', 'Unknown'))
                
                for book, analysis in books_analysis.items():
                    print(f"   📖 {book}: {analysis['count']} chunks, "
                          f"{len(analysis['pages'])} páginas, "
                          f"tipos: {', '.join(analysis['chunk_types'])}")
            
            self.analyze_chunk_distribution()
            
        except Exception as e:
            print(f"❌ Error analizando ChromaDB: {e}")
            self.test_results['chroma_analysis']['error'] = str(e)
    
    def get_sample_documents(self, limit: int = 10) -> List[Dict]:
        """Obtiene una muestra de documentos de ChromaDB."""
        try:
            results = self.chroma_manager.search_documents(
                query="documento texto ley articulo",
                top_k=limit,
                similarity_threshold=0.0
            )
            return results
        except Exception as e:
            print(f"⚠️ Error obteniendo documentos de muestra: {e}")
            return []
    
    def analyze_chunk_distribution(self):
        """Analiza la distribución de tamaños y tipos de chunks."""
        print("\n   📐 DISTRIBUCIÓN DE CHUNKS")
        
        try:
            sample_docs = self.get_sample_documents(limit=50)
            
            if not sample_docs:
                print("   ❌ No hay documentos para analizar")
                return
            
            chunk_sizes = []
            word_counts = []
            chunk_types = []
            quality_scores = []
            
            for doc in sample_docs:
                metadata = doc['metadata']
                text = doc['text']
                
                chunk_sizes.append(len(text))
                word_counts.append(len(text.split()))
                chunk_types.append(metadata.get('type', 'unknown'))
                quality_scores.append(metadata.get('quality_score', 0.5))
            
            # Análisis estadístico sin pandas
            type_distribution = {}
            for chunk_type in chunk_types:
                type_distribution[chunk_type] = type_distribution.get(chunk_type, 0) + 1
            
            analysis = {
                'total_chunks_analyzed': len(sample_docs),
                'avg_chunk_size': sum(chunk_sizes) / len(chunk_sizes),
                'avg_word_count': sum(word_counts) / len(word_counts),
                'min_word_count': min(word_counts),
                'max_word_count': max(word_counts),
                'chunk_type_distribution': type_distribution,
                'avg_quality_score': sum(quality_scores) / len(quality_scores)
            }
            
            self.test_results['chroma_analysis']['distribution'] = analysis
            
            print(f"   📊 Chunks analizados: {analysis['total_chunks_analyzed']}")
            print(f"   📝 Palabras promedio: {analysis['avg_word_count']:.1f}")
            print(f"   📏 Tamaño promedio: {analysis['avg_chunk_size']:.1f} caracteres")
            print(f"   🎯 Calidad promedio: {analysis['avg_quality_score']:.3f}")
            print(f"   📈 Distribución tipos: {analysis['chunk_type_distribution']}")
            
        except Exception as e:
            print(f"   ❌ Error en análisis de distribución: {e}")
    
    def analyze_available_pdfs(self):
        """Analiza los PDFs disponibles en el directorio."""
        print("\n3. 📚 PDFS DISPONIBLES")
        print("-" * 30)
        
        try:
            pdf_files = self.pdf_processor.get_uploaded_pdfs()
            self.test_results['pdf_analysis']['available_pdfs'] = pdf_files
            
            print(f"📁 Total PDFs encontrados: {len(pdf_files)}")
            
            for pdf_file in pdf_files:
                pdf_path = os.path.join(Config.PDFS_DIR, pdf_file)
                file_size = os.path.getsize(pdf_path) if os.path.exists(pdf_path) else 0
                print(f"   📄 {pdf_file} ({file_size / 1024 / 1024:.1f} MB)")
                
        except Exception as e:
            print(f"❌ Error analizando PDFs disponibles: {e}")
            self.test_results['pdf_analysis']['error'] = str(e)
    
    def analyze_pdf_chunking(self, pdf_path: str):
        """Analiza el proceso de chunking para un PDF específico."""
        print(f"\n4. 🔍 ANÁLISIS DE CHUNKING: {os.path.basename(pdf_path)}")
        print("-" * 50)
        
        try:
            strategies = ['semantic', 'adaptive', 'fast']
            chunking_results = {}
            
            for strategy in strategies:
                print(f"\n   🧪 Probando estrategia: {strategy}")
                
                chunks = self.pdf_processor.extract_text_with_structure(
                    pdf_path, 
                    strategy=strategy
                )
                
                if chunks:
                    analysis = self.analyze_chunks_set(chunks, strategy)
                    chunking_results[strategy] = analysis
                    
                    print(f"     ✅ Chunks creados: {len(chunks)}")
                    print(f"     📝 Palabras totales: {analysis['total_words']}")
                    print(f"     📊 Promedio palabras/chunk: {analysis['avg_words_per_chunk']:.1f}")
                    print(f"     🎯 Calidad promedio: {analysis['avg_quality']:.3f}")
                    print(f"     📈 Tipos: {analysis['type_distribution']}")
                else:
                    print(f"     ❌ No se generaron chunks con estrategia {strategy}")
            
            self.test_results['chunk_analysis'][os.path.basename(pdf_path)] = chunking_results
            
            self.compare_chunking_strategies(chunking_results)
            
        except Exception as e:
            print(f"❌ Error analizando chunking del PDF: {e}")
            self.test_results['chunk_analysis']['error'] = str(e)
    
    def analyze_chunks_set(self, chunks: List[Dict], strategy: str) -> Dict:
        """Analiza un conjunto de chunks específico."""
        if not chunks:
            return {}
        
        total_words = 0
        quality_scores = []
        chunk_types = []
        word_counts = []
        
        for chunk in chunks:
            word_count = len(chunk.get('text', '').split())
            total_words += word_count
            word_counts.append(word_count)
            
            quality_scores.append(chunk.get('quality_score', 0.5))
            chunk_types.append(chunk.get('type', 'unknown'))
        
        # Distribución de tipos sin pandas
        type_dist = {}
        for chunk_type in chunk_types:
            type_dist[chunk_type] = type_dist.get(chunk_type, 0) + 1
        
        return {
            'strategy': strategy,
            'total_chunks': len(chunks),
            'total_words': total_words,
            'avg_words_per_chunk': total_words / len(chunks),
            'min_words': min(word_counts),
            'max_words': max(word_counts),
            'avg_quality': sum(quality_scores) / len(quality_scores),
            'type_distribution': type_dist,
            'sample_chunks': chunks[:3]
        }
    
    def compare_chunking_strategies(self, chunking_results: Dict):
        """Compara los resultados de diferentes estrategias de chunking."""
        print("\n   📊 COMPARACIÓN DE ESTRATEGIAS")
        print("   " + "-" * 40)
        
        if not chunking_results:
            print("   ❌ No hay resultados para comparar")
            return
        
        print("\n   Estrategia    | Chunks | Palabras/Chunk | Calidad")
        print("   " + "-" * 50)
        
        for strategy, results in chunking_results.items():
            print(f"   {strategy:<12} | {results['total_chunks']:>6} | "
                  f"{results['avg_words_per_chunk']:>14.1f} | {results['avg_quality']:>.3f}")
        
        # Recomendación
        best_strategy = max(
            chunking_results.items(), 
            key=lambda x: x[1]['avg_quality']
        )[0]
        
        print(f"\n   🏆 Estrategia recomendada: {best_strategy}")
    
    def analyze_quality_metrics(self):
        """Analiza las métricas de calidad del sistema."""
        print("\n5. 📈 MÉTRICAS DE CALIDAD")
        print("-" * 30)
        
        try:
            metrics = self.rag_system._collect_quality_metrics()
            self.test_results['quality_metrics'] = metrics
            
            system_metrics = metrics.get('system', {})
            pdf_metrics = metrics.get('pdf_processor', {})
            text_metrics = metrics.get('text_processor', {})
            
            print(f"🔢 Consultas totales: {system_metrics.get('total_queries', 0)}")
            print(f"✅ Consultas exitosas: {system_metrics.get('successful_queries', 0)}")
            print(f"💾 Cache hits: {system_metrics.get('cache_hits', 0)}")
            print(f"📚 Libros procesados: {system_metrics.get('books_processed', 0)}")
            print(f"🧩 Chunks indexados: {system_metrics.get('total_chunks_indexed', 0)}")
            
            if text_metrics:
                print(f"🎯 Chunks semánticos: {text_metrics.get('semantic_chunks', 0)}")
                print(f"🔄 Chunks fallback: {text_metrics.get('fallback_chunks', 0)}")
                print(f"📏 Tamaño promedio chunk: {text_metrics.get('avg_chunk_size', 0)}")
            
        except Exception as e:
            print(f"❌ Error obteniendo métricas de calidad: {e}")
            self.test_results['quality_metrics']['error'] = str(e)
    
    def generate_report(self):
        """Genera un reporte completo del análisis."""
        print("\n" + "=" * 60)
        print("📋 REPORTE FINAL DEL ANÁLISIS")
        print("=" * 60)
        
        total_docs = self.test_results['chroma_analysis'].get('stats', {}).get('total_documents', 0)
        total_pdfs = len(self.test_results['pdf_analysis'].get('available_pdfs', []))
        system_status = self.test_results['system_status'].get('status', 'unknown')
        
        print(f"📊 RESUMEN EJECUTIVO:")
        print(f"   • Estado del sistema: {system_status}")
        print(f"   • PDFs disponibles: {total_pdfs}")
        print(f"   • Chunks en ChromaDB: {total_docs}")
        print(f"   • Bot: {self.test_results['system_status'].get('bot_name', 'N/A')}")
        
        print(f"\n💡 RECOMENDACIONES:")
        
        if total_docs == 0:
            print("   • ⚠️  No hay chunks en ChromaDB. Procesa algunos PDFs.")
        
        if total_pdfs == 0:
            print("   • ⚠️  No hay PDFs en el directorio. Sube algunos documentos.")
        
        distribution = self.test_results['chroma_analysis'].get('distribution', {})
        if distribution:
            avg_quality = distribution.get('avg_quality_score', 0)
            if avg_quality < 0.6:
                print("   • ⚠️  La calidad promedio de chunks es baja. Revisa la segmentación.")
        
        self.save_report_to_file()
        
        print(f"\n💾 Reporte guardado en: chunk_analysis_report.json")
    
    def save_report_to_file(self):
        """Guarda el reporte completo en un archivo JSON."""
        try:
            serializable_report = self.make_serializable(self.test_results)
            
            with open('chunk_analysis_report.json', 'w', encoding='utf-8') as f:
                json.dump(serializable_report, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"⚠️ Error guardando reporte: {e}")
    
    def make_serializable(self, obj):
        """Convierte un objeto a formato serializable para JSON."""
        if isinstance(obj, (str, int, float, bool, type(None))):
            return obj
        elif isinstance(obj, dict):
            return {key: self.make_serializable(value) for key, value in obj.items()}
        elif isinstance(obj, list):
            return [self.make_serializable(item) for item in obj]
        elif isinstance(obj, set):
            return list(obj)
        else:
            return str(obj)
    
    def test_specific_query(self, query: str, top_k: int = 5):
        """Prueba una consulta específica y analiza los resultados."""
        print(f"\n6. 🔎 PRUEBA DE CONSULTA: '{query}'")
        print("-" * 40)
        
        try:
            results = self.rag_system.ask_question(query)
            
            print(f"✅ Respuesta generada: {len(results.get('answer', ''))} caracteres")
            print(f"📚 Fuentes encontradas: {results.get('results_count', 0)}")
            print(f"⏱️  Tiempo procesamiento: {results.get('processing_time_seconds', 0):.2f}s")
            
            sources = results.get('sources', [])
            if sources:
                print(f"\n📖 FUENTES ENCONTRADAS:")
                for i, source in enumerate(sources, 1):
                    print(f"   {i}. {source.get('book', 'Unknown')} - Página {source.get('page', 'N/A')}")
                    print(f"      Similitud: {source.get('similarity', 'N/A')}")
                    print(f"      Calidad: {source.get('chunk_quality', 'N/A')}")
            
            return results
            
        except Exception as e:
            print(f"❌ Error en consulta de prueba: {e}")
            return None

def main():
    """Función principal para ejecutar el test."""
    analyzer = ChunkAnalysisTest()
    
    # Ejecutar análisis completo
    results = analyzer.run_complete_analysis()
    
    # Probar algunas consultas específicas
    test_queries = [
        "¿Qué dice sobre contratos?",
        "Explícame sobre derechos",
        "Información sobre obligaciones"
    ]
    
    for query in test_queries:
        analyzer.test_specific_query(query)
    
    print("\n🎉 ANÁLISIS COMPLETADO!")
    print("Revisa el archivo 'chunk_analysis_report.json' para detalles completos.")

if __name__ == "__main__":
    main()