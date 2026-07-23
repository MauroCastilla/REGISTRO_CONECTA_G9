# src/embedding_service.py
import numpy as np
from sentence_transformers import SentenceTransformer
from typing import List
import logging

logger = logging.getLogger(__name__)

class EmbeddingService:
    """Servicio unificado de embeddings para todo el sistema"""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(EmbeddingService, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if not self._initialized:
            self.model = SentenceTransformer('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')
            self._initialized = True
            logger.info("✅ EmbeddingService inicializado (Singleton)")
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Genera embeddings para documentos"""
        return self.model.encode(texts, show_progress_bar=False).tolist()
    
    def embed_query(self, text: str) -> List[float]:
        """Genera embedding para consulta"""
        return self.model.encode([text]).tolist()[0]