# tests/test_show_chroma_chunks.py
import sys
import os

# Agregar el directorio raíz al path para que encuentre los módulos
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.insert(0, parent_dir)

try:
    from src.chroma_manager import ChromaManager
    print("✅ Módulos importados correctamente")
except ImportError as e:
    print(f"❌ Error importando módulos: {e}")
    sys.exit(1)

def show_specific_pages_and_last_chunks():
    """Muestra chunks específicos de páginas 41, 42, 43 y los últimos 5 chunks"""
    try:
        chroma = ChromaManager()

        print("🎯 REGISTROCONECTA - CHUNKS ESPECÍFICOS")
        print("📦 Conectando a ChromaDB...")
        print("=" * 80)

        # Obtener estadísticas de la colección
        stats = chroma.get_collection_stats()
        print(f"📊 ESTADÍSTICAS DE LA COLECCIÓN:")
        print(f"   • Total de documentos: {stats.get('total_documents', 0)}")
        print(f"   • Libros únicos: {stats.get('unique_books', 0)}")
        print(f"   • Estado: {stats.get('status', 'Desconocido')}")
        print()

        # ✅ CORRECCIÓN DEFINITIVA: Solo documentos y metadatas
        docs = chroma.collection.get(include=["documents", "metadatas"])
        
        total_chunks = len(docs.get("documents", []))
        
        if total_chunks == 0:
            print("❌ No hay chunks almacenados en ChromaDB")
            return

        print(f"✅ Se encontraron {total_chunks} chunks en total\n")

        # 1. BUSCAR CHUNKS DE PÁGINAS 41, 42, 43
        target_pages = [41, 42, 43]
        found_chunks = []
        
        print("🔍 BUSCANDO CHUNKS DE PÁGINAS 41, 42, 43:")
        print("-" * 60)
        
        for i in range(total_chunks):
            metadata = docs["metadatas"][i] if i < len(docs["metadatas"]) else {}
            page = metadata.get('page')
            
            # Convertir página a número si es posible
            try:
                page_num = int(page) if page and str(page).isdigit() else None
            except:
                page_num = None
            
            if page_num in target_pages:
                chunk_id = f"chunk_{i}"
                text = docs["documents"][i]
                
                found_chunks.append({
                    'index': i,
                    'id': chunk_id,
                    'page': page_num,
                    'book': metadata.get('book', 'No especificado'),
                    'type': metadata.get('type', 'No especificado'),
                    'word_count': metadata.get('word_count', len(text.split())),
                    'text': text
                })
        
        # Mostrar chunks encontrados de páginas específicas
        if found_chunks:
            for chunk in found_chunks:
                print(f"📄 PÁGINA {chunk['page']} - CHUNK #{chunk['index'] + 1}")
                print(f"   🆔 ID: {chunk['id']}")
                print(f"   📘 Libro: {chunk['book']}")
                print(f"   🏷️ Tipo: {chunk['type']}")
                print(f"   📊 Palabras: {chunk['word_count']}")
                
                # Mostrar texto completo o preview
                text_preview = chunk['text'][:50000] + "..." if len(chunk['text']) > 50000 else chunk['text']
                print(f"   📝 Texto: {text_preview}")
                print("-" * 60)
        else:
            print("❌ No se encontraron chunks para las páginas 41, 42, 43")
        
        print("\n")

        # 2. MOSTRAR LOS ÚLTIMOS 5 CHUNKS
        print("📋 ÚLTIMOS 5 CHUNKS PROCESADOS:")
        print("-" * 60)
        
        last_chunks_start = max(0, total_chunks - 20)
        
        for i in range(last_chunks_start, total_chunks):
            chunk_id = f"chunk_{i}"
            text = docs["documents"][i]
            metadata = docs["metadatas"][i] if i < len(docs["metadatas"]) else {}
            
            position = i + 1
            
            print(f"🎯 CHUNK #{position} (de {total_chunks})")
            print(f"   📍 Posición: {position}/{total_chunks}")
            print(f"   🆔 ID único: {chunk_id}")
            print(f"   📘 Libro: {metadata.get('book', 'No especificado')}")
            print(f"   📄 Página: {metadata.get('page', 'N/A')}")
            print(f"   🏷️ Tipo: {metadata.get('type', 'No especificado')}")
            print(f"   📊 Calidad: {metadata.get('quality_score', 'N/A')}")
            print(f"   📝 Palabras: {metadata.get('word_count', len(text.split()))}")
            print(f"   📏 Categoría: {metadata.get('chunk_size_category', 'N/A')}")
            
            # Mostrar preview del texto
            text_preview = text[:4000] + "..." if len(text) > 4000 else text
            print(f"   📋 Texto: {text_preview}")
            
            print("-" * 60)
            print()

    except Exception as e:
        print(f"❌ Error al recuperar chunks: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("🚀 INICIANDO VISOR DE CHUNKS ESPECÍFICOS")
    print()
    show_specific_pages_and_last_chunks()