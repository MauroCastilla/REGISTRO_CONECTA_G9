# reset_chromadb.py
import os
import shutil

def reset_chromadb():
    """Elimina completamente la base de datos ChromaDB"""
    
    chroma_paths = [
        "./chroma_db",
        "./chromadb",
        "./data/chroma_db",
        "~/.chroma",
        "./.chroma"
    ]
    
    deleted_count = 0
    for path in chroma_paths:
        full_path = os.path.expanduser(path)
        if os.path.exists(full_path):
            try:
                if os.path.isdir(full_path):
                    shutil.rmtree(full_path)
                    print(f"✅ Eliminado: {full_path}")
                    deleted_count += 1
                else:
                    os.remove(full_path)
                    print(f"✅ Eliminado: {full_path}")
                    deleted_count += 1
            except Exception as e:
                print(f"❌ Error eliminando {full_path}: {e}")
    
    # Buscar en directorio actual
    current_dir = "."
    for item in os.listdir(current_dir):
        if "chroma" in item.lower() and os.path.isdir(item):
            try:
                shutil.rmtree(item)
                print(f"✅ Eliminado: {item}")
                deleted_count += 1
            except Exception as e:
                print(f"❌ Error eliminando {item}: {e}")
    
    if deleted_count > 0:
        print(f"\n🎉 ChromaDB limpiada. {deleted_count} elementos eliminados.")
    else:
        print("\nℹ️ No se encontraron datos de ChromaDB.")

if __name__ == "__main__":
    print("🚨 ¿Eliminar TODOS los datos de ChromaDB? (y/N): ")
    confirmation = input().strip().lower()
    if confirmation in ['y', 'yes', 'sí', 'si']:
        reset_chromadb()
    else:
        print("❌ Operación cancelada")