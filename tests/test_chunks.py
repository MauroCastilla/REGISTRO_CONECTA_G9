# test_chunks.py
import random
import re
import numpy as np
from typing import List, Dict

class MockEmbeddings:
    """Mock de embeddings para testing sin usar APIs reales"""
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Genera embeddings mock para testing"""
        embeddings = []
        for text in texts:
            # Crear embedding mock basado en longitud del texto
            # Esto es solo para prueba, no para producción
            embedding_size = 1536  # Típico de OpenAI
            np.random.seed(hash(text) % 10000)  # Seed reproducible por texto
            embedding = np.random.normal(0, 0.1, embedding_size).tolist()
            embeddings.append(embedding)
        return embeddings

class TextProcessor:
    def __init__(self):
        self.semantic_buffer_size = 1
        self.breakpoint_percentile = 200
    
    def clean_text(self, text: str) -> str:
        if not text:
            return ""
        text = text.lower()
        text = re.sub(r'(\w+)-\n(\w+)', r'\1\2', text)
        text = re.sub(r'\n+', ' ', text)
        text = re.sub(r'[ ]+', ' ', text)
        text = re.sub(r'[^\w\s.,;:!?()\-]', '', text)
        text = re.sub(r'\s+([.,;:!?])', r'\1', text)
        text = re.sub(r'([.,;:!?])\s+', r'\1 ', text)
        return text.strip()
    
    def split_into_sentences(self, text: str) -> List[str]:
        sentences = re.split(r'(?<=[.!?])\s+', text)
        clean_sentences = []
        for sentence in sentences:
            cleaned = sentence.strip()
            if cleaned and len(cleaned.split()) > 0:
                clean_sentences.append(cleaned)
        return clean_sentences
    
    def combine_sentences(self, sentences: List[Dict], buffer_size: int = 1) -> List[Dict]:
        combined = []
        for i in range(len(sentences)):
            combined_sentence = ''
            for j in range(i - buffer_size, i):
                if j >= 0:
                    combined_sentence += sentences[j]['sentence'] + ' '
            combined_sentence += sentences[i]['sentence']
            for j in range(i + 1, i + 1 + buffer_size):
                if j < len(sentences):
                    combined_sentence += ' ' + sentences[j]['sentence']
            sentence_dict = sentences[i].copy()
            sentence_dict['combined_sentence'] = combined_sentence.strip()
            combined.append(sentence_dict)
        return combined
    
    def calculate_cosine_distances(self, sentences: List[Dict], embeddings: List[List[float]]) -> List[Dict]:
        from sklearn.metrics.pairwise import cosine_similarity
        distances = []
        for i in range(len(sentences) - 1):
            embedding_current = embeddings[i]
            embedding_next = embeddings[i + 1]
            similarity = cosine_similarity([embedding_current], [embedding_next])[0][0]
            distance = 1 - similarity
            distances.append(distance)
            sentences[i]['distance_to_next'] = distance
        if sentences:
            sentences[-1]['distance_to_next'] = None
        return distances, sentences
    
    def find_semantic_breakpoints(self, distances: List[float]) -> List[int]:
        if not distances:
            return []
        breakpoint_threshold = np.percentile(distances, self.breakpoint_percentile)
        breakpoint_indices = [i for i, distance in enumerate(distances) if distance > breakpoint_threshold]
        return breakpoint_indices
    
    def create_semantic_chunks(self, sentences: List[Dict], breakpoints: List[int], book: str, page: int) -> List[Dict]:
        chunks = []
        start_index = 0
        for breakpoint_index in breakpoints:
            end_index = breakpoint_index
            group_sentences = sentences[start_index:end_index + 1]
            combined_text = ' '.join([s['sentence'] for s in group_sentences])
            chunk_id = f"{book}_p{page}_chunk{len(chunks)}"
            chunks.append({
                'text': combined_text,
                'book': book,
                'page': page,
                'chunk_id': chunk_id,
                'type': 'semantic_chunk',
                'word_count': len(combined_text.split()),
                'sentence_count': len(group_sentences),
                'start_sentence_index': start_index,
                'end_sentence_index': end_index
            })
            start_index = breakpoint_index + 1
        if start_index < len(sentences):
            group_sentences = sentences[start_index:]
            combined_text = ' '.join([s['sentence'] for s in group_sentences])
            chunk_id = f"{book}_p{page}_chunk{len(chunks)}"
            chunks.append({
                'text': combined_text,
                'book': book,
                'page': page,
                'chunk_id': chunk_id,
                'type': 'semantic_chunk',
                'word_count': len(combined_text.split()),
                'sentence_count': len(group_sentences),
                'start_sentence_index': start_index,
                'end_sentence_index': len(sentences) - 1
            })
        return chunks
    
    def process_text(self, text: str, book: str, page: int, embeddings_model) -> List[Dict]:
        cleaned_text = self.clean_text(text)
        sentence_list = self.split_into_sentences(cleaned_text)
        
        if len(sentence_list) <= 1:
            return [{
                'text': cleaned_text,
                'book': book,
                'page': page,
                'chunk_id': f"{book}_p{page}_chunk0",
                'type': 'single_chunk',
                'word_count': len(cleaned_text.split()),
                'sentence_count': 1
            }]
        
        sentences = [{'sentence': sent, 'index': i} for i, sent in enumerate(sentence_list)]
        sentences = self.combine_sentences(sentences, self.semantic_buffer_size)
        
        try:
            combined_texts = [s['combined_sentence'] for s in sentences]
            embeddings = embeddings_model.embed_documents(combined_texts)
            distances, sentences_with_distances = self.calculate_cosine_distances(sentences, embeddings)
            breakpoints = self.find_semantic_breakpoints(distances)
            chunks = self.create_semantic_chunks(sentences_with_distances, breakpoints, book, page)
            print(f"✅ Fragmentación semántica: {len(sentence_list)} oraciones → {len(chunks)} chunks")
            return chunks
        except Exception as e:
            print(f"❌ Error: {e}")
            return [{
                'text': cleaned_text,
                'book': book,
                'page': page,
                'chunk_id': f"{book}_p{page}_chunk0",
                'type': 'fallback_chunk',
                'word_count': len(cleaned_text.split()),
                'sentence_count': len(sentence_list)
            }]

def test_semantic_chunking():
    """Test de fragmentación semántica con texto de ejemplo"""
    
    # Texto de ejemplo para probar
    sample_text = """
    La inteligencia artificial está transformando la manera en que trabajamos. 
    Las empresas están adoptando estas tecnologías para mejorar su eficiencia. 
    Sin embargo, existen preocupaciones sobre el impacto en el empleo.
    
    Por otro lado, la IA también crea nuevas oportunidades laborales. 
    Los trabajos del futuro requerirán habilidades diferentes. 
    La educación debe adaptarse a estos cambios.
    
    Es importante encontrar un balance entre tecnología y humanidad. 
    La ética en IA será crucial para el desarrollo sostenible. 
    Todos tenemos un papel que desempeñar en este proceso.
    """
    
    print("🧪 TEST DE FRAGMENTACIÓN SEMÁNTICA")
    print("=" * 60)
    
    # Procesar texto
    processor = TextProcessor()
    embeddings_model = MockEmbeddings()
    
    chunks = processor.process_text(
        text=sample_text,
        book="test_document",
        page=1,
        embeddings_model=embeddings_model
    )
    
    # Mostrar resultados
    print(f"\n📊 RESULTADOS:")
    print(f"• Total chunks generados: {len(chunks)}")
    
    # Mostrar todos los chunks
    for i, chunk in enumerate(chunks, 1):
        print(f"\n" + "=" * 80)
        print(f"🔍 CHUNK {i}")
        print("=" * 80)
        print(f"📁 ID: {chunk['chunk_id']}")
        print(f"📄 Página: {chunk['page']}")
        print(f"🏷️  Tipo: {chunk['type']}")
        print(f"📝 Palabras: {chunk['word_count']}")
        print(f"💬 Oraciones: {chunk.get('sentence_count', 'N/A')}")
        print(f"📊 Posición oraciones: {chunk.get('start_sentence_index', 'N/A')}-{chunk.get('end_sentence_index', 'N/A')}")
        print("\n" + "-" * 40)
        print("📖 CONTENIDO:")
        print("-" * 40)
        print(chunk['text'])
        print("\n" + "=" * 80)
    
    # Estadísticas
    if chunks:
        word_counts = [chunk['word_count'] for chunk in chunks]
        print(f"\n📈 ESTADÍSTICAS:")
        print(f"• Rango de palabras: {min(word_counts)} - {max(word_counts)}")
        print(f"• Promedio: {sum(word_counts)/len(word_counts):.1f} palabras por chunk")

def test_with_your_pdf():
    """Si quieres probar con tu PDF real"""
    # Solo necesitas cambiar esta ruta
    pdf_path = "./data/pdfs/tu_documento.pdf"
    
    # Aquí iría el código para extraer texto del PDF
    # Pero para el test usamos texto de ejemplo
    
    test_semantic_chunking()

if __name__ == "__main__":
    test_semantic_chunking()