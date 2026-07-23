# tests/check_all_imports.py
import sys
import os
import importlib

def check_file_imports():
    """Verifica imports en cada archivo individualmente"""
    print("🔍 Verificando imports archivo por archivo...")
    
    # Agregar src al path
    sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
    
    files_to_check = [
        'src.pdf_processor',
        'src.chunk_analyzer', 
        'src.chroma_manager',
        'src.database_manager',
        'src.deepseek_client',
        'src.processing_pipeline',
        'config'
    ]
    
    all_ok = True
    
    for file_path in files_to_check:
        try:
            module = importlib.import_module(file_path)
            print(f"✅ {file_path}")
        except ImportError as e:
            print(f"❌ {file_path}: {e}")
            all_ok = False
        except Exception as e:
            print(f"⚠️  {file_path}: {e}")
            all_ok = False
    
    if all_ok:
        print("🎉 Todos los archivos importan correctamente!")
    else:
        print("❌ Hay problemas con algunos imports")
    
    return all_ok

if __name__ == "__main__":
    check_file_imports()