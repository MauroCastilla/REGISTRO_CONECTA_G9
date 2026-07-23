# tests/test_complete_flow.py
import os
import sys
import json

# Agregar src al path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.rag_system import RAGSystem
from src.chroma_manager import ChromaManager

def test_complete_flow():
    """Test completo del flujo de pregunta-respuesta"""
    print("🔄 TEST DE FLUJO COMPLETO")
    print("=" * 50)
    
    # Inicializar sistema
    print("1. Inicializando sistema...")
    rag_system = RAGSystem()
    
    # Verificar estado
    status = rag_system.get_system_status()
    print(f"   ✅ Sistema inicializado")
    print(f"   📊 Documentos en DB: {status['chroma_db'].get('total_documents', 0)}")
    print(f"   🤖 AI habilitada: {status.get('ai_enabled', False)}")  # ✅ CORREGIDO
    
    # Preguntas de prueba
    test_questions = [
        "¿Qué es un predio?",
        "¿Cómo se registra una propiedad?",
        "¿Qué documentos necesito para SUNARP?",
        "¿Qué es la inscripción de predios?"
    ]
    
    print("\n2. Probando preguntas:")
    for i, question in enumerate(test_questions, 1):
        print(f"\n   {i}. ❓ '{question}'")
        
        # Obtener contexto primero (para debug)
        chroma_manager = ChromaManager()
        search_results = chroma_manager.search_documents(question, top_k=2)
        
        print(f"      🔍 Documentos encontrados: {len(search_results)}")
        for j, result in enumerate(search_results):
            print(f"         {j+1}. {result['metadata']['book']} (p{result['metadata']['page']}) - Sim: {result['similarity_score']:.2f}")
        
        # Hacer pregunta completa
        response = rag_system.ask_question(question)
        
        print(f"      🤖 Respuesta: {response['answer'][:100]}...")
        print(f"      📚 Fuentes: {len(response['sources'])}")
        print(f"      ⚡ AI: {'✅' if response.get('ai_enabled', False) else '❌'}")  # ✅ CORREGIDO
        
        if 'error' in response:
            print(f"      ❌ Error: {response['error']}")

def analyze_context_quality():
    """Analiza la calidad del contexto enviado a la API"""
    print("\n🔍 ANÁLISIS DE CALIDAD DE CONTEXTO")
    print("=" * 50)
    
    chroma_manager = ChromaManager()
    
    # Diferentes tipos de preguntas
    question_types = {
        "simple": "¿Qué es un predio?",
        "procedimental": "¿Cómo registro una propiedad?",
        "complex": "¿Cuáles son los requisitos para la inscripción de predios rurales?"
    }
    
    for type_name, question in question_types.items():
        print(f"\n📖 Tipo: {type_name.upper()}")
        print(f"   Pregunta: '{question}'")
        
        results = chroma_manager.search_documents(question, top_k=3)
        
        # Análisis de resultados
        total_chars = 0
        relevant_docs = 0
        
        for i, result in enumerate(results):
            similarity = result['similarity_score']
            text_length = len(result['text'])
            total_chars += text_length
            
            # Considerar relevante si similitud > 0.7
            if similarity > 0.7:
                relevant_docs += 1
            
            print(f"      Doc {i+1}: {similarity:.2f} sim, {text_length} chars, {result['metadata']['book']}")
        
        print(f"   📊 Resumen: {len(results)} docs, {relevant_docs} relevantes, {total_chars} chars total")
        
        # Construir contexto de ejemplo
        context = "\n".join([f"Doc {i+1}: {r['text'][:200]}..." for i, r in enumerate(results)])
        print(f"   📝 Contexto ejemplo: {context[:150]}...")

if __name__ == "__main__":
    test_complete_flow()
    analyze_context_quality()