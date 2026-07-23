# tests/test_embedding_system.py
import sys
import os

# Agregar el directorio src al path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.processing_pipeline import ProcessingPipeline
from config import Config

def test_complete_system():
    """Prueba el sistema completo de embeddings"""
    try:
        pipeline = ProcessingPipeline()
        
        print("🧪 PROBANDO SISTEMA DE EMBEDDINGS...")
        
        # Procesar un libro de prueba
        pdf_files = pipeline.pdf_processor.get_uploaded_pdfs()
        
        if not pdf_files:
            print("❌ No hay PDFs en el directorio data/pdfs/")
            # Crear directorio si no existe
            os.makedirs(Config.PDFS_DIR, exist_ok=True)
            print(f"✅ Directorio creado: {Config.PDFS_DIR}")
            print("📁 Por favor, coloca algunos PDFs en esta carpeta y vuelve a ejecutar")
            return
        
        test_pdf = pdf_files[0]
        pdf_path = os.path.join(Config.PDFS_DIR, test_pdf)  # CORREGIDO
        
        print(f"📚 Procesando: {test_pdf}")
        result = pipeline.process_single_book(pdf_path)
        
        if 'error' in result:
            print(f"❌ Error: {result['error']}")
            return
        
        print("\n📊 RESULTADOS:")
        print(f"• Tiempo procesamiento: {result.get('processing_time_seconds', 'N/A')}s")
        print(f"• Chunks generados: {result['chunks_analysis']['total_chunks']}")
        print(f"• Calidad: {result['chunks_analysis']['quality_score']}%")
        
        # Probar búsqueda (CORREGIDO)
        print("\n🔍 PROBANDO BÚSQUEDA...")
        test_query = "¿Qué es un predio?"
        results = pipeline.chroma_manager.search_documents(test_query, top_k=3)  # Cambiado
        
        print(f"Resultados para: '{test_query}'")
        for i, res in enumerate(results):
            print(f"{i+1}. {res['metadata']['book']} (p{res['metadata']['page']})")
            print(f"   Similitud: {res['similarity_score']:.2f}")
            print(f"   Texto: {res['text'][:100]}...")
    
    except Exception as e:
        print(f"❌ Error en el test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_complete_system()