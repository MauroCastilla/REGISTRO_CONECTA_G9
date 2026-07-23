# tests/debug_api_requests.py
import requests
import json
import os
import sys
from dotenv import load_dotenv

# Agregar src al path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.chroma_manager import ChromaManager
from config import Config

def debug_api_request():
    """Debug completo de lo que se envía a la API"""
    print("🔍 DEBUG DE SOLICITUDES API")
    print("=" * 60)
    
    # Cargar variables de entorno
    load_dotenv()
    api_key = os.getenv('DEEPSEEK_API_KEY')
    
    print(f"📋 API Key: {'✅ Configurada' if api_key and api_key != 'tu_api_key_real_aqui' else '❌ No configurada'}")
    if api_key and api_key != "tu_api_key_real_aqui":
        print(f"   Key: {api_key[:10]}...{api_key[-4:]}")
    
    # 1. Probar ChromaDB y obtener contexto real
    print("\n1. 📚 PROBANDO CHROMADB...")
    chroma_manager = ChromaManager()
    
    # Consulta de prueba
    test_query = "¿Qué es un predio?"
    print(f"   Consulta: '{test_query}'")
    
    search_results = chroma_manager.search_documents(test_query, top_k=2)
    print(f"   Resultados encontrados: {len(search_results)}")
    
    # Construir contexto como lo hace el sistema real
    context = "DOCUMENTOS RELEVANTES:\n\n"
    for i, result in enumerate(search_results):
        context += f"--- Fuente: {result['metadata']['book']}, Página {result['metadata']['page']} ---\n"
        context += f"{result['text']}\n\n"
        print(f"   📖 Documento {i+1}: {result['metadata']['book']} (p{result['metadata']['page']})")
        print(f"      Similitud: {result['similarity_score']:.2f}")
        print(f"      Texto: {result['text'][:100]}...")
    
    # 2. Construir prompt completo
    print("\n2. 📝 CONSTRUYENDO PROMPT...")
    prompt = f"""
    Eres REGI, un asistente especializado en SUNARP, predios, registros públicos y propiedad.

    INFORMACIÓN DE CONTEXTO (de documentos oficiales):
    {context}

    PREGUNTA DEL USUARIO:
    {test_query}

    INSTRUCCIONES ESTRICTAS:
    1. Responde ÚNICAMENTE con la información del contexto proporcionado
    2. Si el contexto no contiene información relevante, di amablemente que no puedes responder basado en los documentos disponibles
    3. Sé claro, conciso y útil para el público general
    4. AL FINAL de tu respuesta, menciona las fuentes específicas que usaste (libro y página)
    5. No inventes información bajo ninguna circunstancia
    6. Usa un lenguaje profesional pero accesible

    RESPUESTA:
    """
    
    print(f"   Longitud del contexto: {len(context)} caracteres")
    print(f"   Longitud del prompt: {len(prompt)} caracteres")
    print(f"   Tokens estimados: ~{len(prompt.split())} tokens")
    
    # 3. Mostrar payload completo que se enviaría
    print("\n3. 🚀 PAYLOAD COMPLETO PARA API:")
    payload = {
        "model": "deepseek-chat",
        "messages": [
            {
                "role": "system",
                "content": "Eres un asistente especializado en temas registrales de SUNARP. Responde siempre en español de manera clara y precisa."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.3,
        "max_tokens": 1000,
        "stream": False
    }
    
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    
    # 4. Probar envío real a la API (solo si hay API key)
    if api_key and api_key != "tu_api_key_real_aqui":
        print("\n4. 🔄 ENVIANDO SOLICITUD REAL A API...")
        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "RegistroConecta-Debug/1.0"
            }
            
            print("   Enviando solicitud...")
            response = requests.post(
                Config.DEEPSEEK_API_URL,
                headers=headers,
                json=payload,
                timeout=30
            )
            
            print(f"   Status Code: {response.status_code}")
            print(f"   Headers: {dict(response.headers)}")
            
            if response.status_code == 200:
                result = response.json()
                print("   ✅ Respuesta exitosa!")
                print(f"   Respuesta: {result['choices'][0]['message']['content']}")
                
                # Información de uso
                if 'usage' in result:
                    usage = result['usage']
                    print(f"   📊 Uso de tokens:")
                    print(f"      Prompt: {usage.get('prompt_tokens', 'N/A')}")
                    print(f"      Completación: {usage.get('completion_tokens', 'N/A')}")
                    print(f"      Total: {usage.get('total_tokens', 'N/A')}")
            else:
                print(f"   ❌ Error: {response.status_code}")
                print(f"   Respuesta: {response.text}")
                
        except Exception as e:
            print(f"   ❌ Error en la solicitud: {e}")
    else:
        print("\n4. ⏸️  SKIP: No hay API key configurada para prueba real")
        print("   💡 Ejecuta: python setup_deepseek.py")
    
    print("\n" + "=" * 60)
    print("🎉 Debug completado")

if __name__ == "__main__":
    debug_api_request()