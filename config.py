# config.py
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # DeepSeek API
    DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY')
    DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"
    
    # Rutas - ASEGURAR QUE EXISTEN
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    PDFS_DIR = os.path.join(BASE_DIR, 'data', 'pdfs')
    CHROMA_DIR = os.path.join(BASE_DIR, 'data', 'chroma_db')
    
    # Crear directorios si no existen
    os.makedirs(PDFS_DIR, exist_ok=True)
    os.makedirs(CHROMA_DIR, exist_ok=True)
    
    # Modelos
    EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    LLM_MODEL = "deepseek-chat"
    
    # Configuración RAG
    TOP_K_RESULTS = 3
    CHUNK_SIZE = 500
    CHUNK_OVERLAP = 50