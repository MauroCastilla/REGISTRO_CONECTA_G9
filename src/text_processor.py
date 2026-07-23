# src/text_processor_fixed.py

import re
import logging
import hashlib
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class TextProcessor:
    """
    Procesador de texto optimizado para detección inteligente de párrafos
    y creación de chunks balanceados.
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = {
            'min_chunk_words': 50,
            'max_chunk_words': 140,
            'ideal_chunk_words': 90,
            'preserve_special_chars': True,
            'remove_headers_footers': True,
            'header_lines': 5,
            'footer_lines': 5
        }

        if config:
            self.config.update(config)
            
        # Patrones MEJORADOS para cabeceras y pies de página
        self.header_patterns = [
            # Patrones para líneas completas
            r"^Tribunal Registral\s*Precedentes de Observancia Obligatoria$",
            r"^Tribunal Registral\s*Acuerdos Plenarios$",
            r"^TRIBUNAL REGISTRAL\s*PRECEDENTES DE OBSERVANCIA OBLIGATORIA$",
            r"^TRIBUNAL REGISTRAL\s*ACUERDOS PLENARIOS$",
            r"^Precedentes de Observancia Obligatoria$",
            r"^Acuerdos Plenarios$",
            
            # Patrones para texto que COMIENZA con estas frases
            r"^Tribunal Registral\s+.*$",
            r"^TRIBUNAL REGISTRAL\s+.*$",
            r"^Precedentes de Observancia Obligatoria\s+.*$",
            r"^Acuerdos Plenarios\s+.*$",
        ]
        
        self.footer_patterns = [
            # Patrones para líneas completas
            r"^Página\s*\d+\s*de\s*\d+$",
            r"^Página\s*\d+\s*\|\s*\d+$",
            r"^Pág\.\s*\d+\s*de\s*\d+$",
            r"^Pág\.\s*\d+\s*\|\s*\d+$",
            r"^-\s*\d+\s*-$",
            r"^\d+\s*$",
            r"^P á gin a \s*\d+\s*\d+$",
            
            # Patrones para texto que CONTIENE estas frases
            r"^.*Página.*\d+.*$",
            r"^.*Pág\..*\d+.*$",
        ]

    def remove_headers_footers(self, text: str) -> str:
        """
        Elimina cabeceras y pies de página solo si están al inicio o final del texto.
        Versión MEJORADA con patrones más flexibles.
        """
        if not text or not self.config['remove_headers_footers']:
            return text
            
        lines = text.split('\n')
        if len(lines) <= 1:
            return text
        
        total_lines = len(lines)
        cleaned_lines = []
        
        headers_removed = 0
        footers_removed = 0
        
        for i, line in enumerate(lines):
            line_clean = line.strip()
            should_remove = False
            
            # Verificar cabeceras en las primeras líneas
            if i < self.config['header_lines']:
                for pattern in self.header_patterns:
                    if re.match(pattern, line_clean, re.IGNORECASE):
                        should_remove = True
                        headers_removed += 1
                        logger.debug(f"🔍 Cabecera detectada y eliminada (línea {i+1}): '{line_clean}'")
                        break
            
            # Verificar pies de página en las últimas líneas
            if not should_remove and i >= total_lines - self.config['footer_lines']:
                for pattern in self.footer_patterns:
                    if re.match(pattern, line_clean, re.IGNORECASE):
                        should_remove = True
                        footers_removed += 1
                        logger.debug(f"🔍 Pie de página detectado y eliminado (línea {i+1}): '{line_clean}'")
                        break
            
            # Verificación adicional para líneas que son solo números
            if not should_remove and i >= total_lines - self.config['footer_lines']:
                if re.match(r'^\d+$', line_clean):
                    should_remove = True
                    footers_removed += 1
            
            if not should_remove:
                cleaned_lines.append(line)
        
        cleaned_text = '\n'.join(cleaned_lines)
        
        if headers_removed > 0 or footers_removed > 0:
            logger.info(f"🗑️ Eliminadas {headers_removed} cabeceras y {footers_removed} pies de página")
            
        return cleaned_text

    def remove_headers_footers_aggressive(self, text: str) -> str:
        """
        Método MÁS AGRESIVO para eliminar cabeceras y pies de página.
        Elimina las frases específicas sin importar la posición en la línea.
        """
        if not text or not self.config['remove_headers_footers']:
            return text
            
        lines = text.split('\n')
        if len(lines) <= 1:
            return text
        
        total_lines = len(lines)
        cleaned_lines = []
        
        headers_removed = 0
        footers_removed = 0
        
        # Frases específicas a eliminar (sin regex, texto exacto)
        header_phrases = [
            "Tribunal Registral Precedentes de Observancia Obligatoria",
            "Tribunal Registral Acuerdos Plenarios", 
            "TRIBUNAL REGISTRAL PRECEDENTES DE OBSERVANCIA OBLIGATORIA",
            "TRIBUNAL REGISTRAL ACUERDOS PLENARIOS",
            "Precedentes de Observancia Obligatoria",
            "Acuerdos Plenarios"
        ]
        
        footer_phrases = [
            "Página",
            "Pág."
        ]
        
        for i, line in enumerate(lines):
            original_line = line
            line_clean = line.strip()
            should_remove_line = False
            
            # Verificar cabeceras en las primeras líneas
            if i < self.config['header_lines']:
                for phrase in header_phrases:
                    if phrase.lower() in line_clean.lower():
                        # Si la línea contiene SOLO la frase de cabecera, eliminar toda la línea
                        if line_clean.lower() == phrase.lower() or line_clean.lower().startswith(phrase.lower()):
                            should_remove_line = True
                            headers_removed += 1
                            logger.debug(f"🔍 Cabecera eliminada (línea {i+1}): '{line_clean}'")
                            break
                        else:
                            # Si la frase está dentro de otro texto, solo eliminar la frase
                            line = line.replace(phrase, "").strip()
                            headers_removed += 1
                            logger.debug(f"🔍 Frase de cabecera removida (línea {i+1}): '{phrase}'")
            
            # Verificar pies de página en las últimas líneas  
            if not should_remove_line and i >= total_lines - self.config['footer_lines']:
                for phrase in footer_phrases:
                    if phrase.lower() in line_clean.lower():
                        # Si la línea contiene patrón de página, eliminar toda la línea
                        if any(word in line_clean.lower() for word in ['página', 'pág.']) and any(c.isdigit() for c in line_clean):
                            should_remove_line = True
                            footers_removed += 1
                            logger.debug(f"🔍 Pie de página eliminado (línea {i+1}): '{line_clean}'")
                            break
            
            if not should_remove_line:
                cleaned_lines.append(line)
        
        cleaned_text = '\n'.join(cleaned_lines)
        
        if headers_removed > 0 or footers_removed > 0:
            logger.info(f"🗑️ Eliminadas {headers_removed} cabeceras y {footers_removed} pies de página")
            
        return cleaned_text

    def clean_text(self, text: str) -> str:
        """Limpieza básica preservando estructura."""
        if not text or not text.strip():
            return ""

        # PRIMERO: Eliminar cabeceras y pies de página solo al inicio/final
        # Usar el método AGGRESIVO para mejor limpieza
        text = self.remove_headers_footers_aggressive(text)
        
        # LUEGO: Limpieza normal del texto
        text = re.sub(r'\s+', ' ', text.strip())
        
        if self.config['preserve_special_chars']:
            text = re.sub(r'[^\w\s.,;:!?()\-–—§%$©®@#/\\]', '', text)
        else:
            text = re.sub(r'[^\w\s.,;:!?()\-–—]', '', text)

        # Corregir espacios alrededor de puntuación
        text = re.sub(r'\s+([.,;:!?])', r'\1', text)
        text = re.sub(r'([.,;:!?])(?=\w)', r'\1 ', text)

        return text

    # ... (el resto de los métodos se mantienen igual)
    def detect_paragraphs(self, text: str) -> List[str]:
        """
        Detección robusta de párrafos usando múltiples estrategias.
        """
        if not text:
            return []

        paragraphs = []
        
        # Estrategia 1: Dividir por saltos de línea dobles (párrafos naturales)
        lines = text.split('\n')
        current_paragraph = []
        
        for line in lines:
            line = line.strip()
            if not line:
                if current_paragraph:
                    paragraphs.append(' '.join(current_paragraph))
                    current_paragraph = []
                continue
                
            # Verificar si la línea parece ser un nuevo párrafo
            if self._is_new_paragraph(line, current_paragraph):
                if current_paragraph:
                    paragraphs.append(' '.join(current_paragraph))
                current_paragraph = [line]
            else:
                current_paragraph.append(line)
        
        # Último párrafo
        if current_paragraph:
            paragraphs.append(' '.join(current_paragraph))

        # Si no detectamos párrafos, usar oraciones
        if len(paragraphs) <= 1:
            return self._split_into_paragraphs_by_sentences(text)
            
        return paragraphs

    def _is_new_paragraph(self, line: str, current_paragraph: List[str]) -> bool:
        """Determina si una línea indica un nuevo párrafo."""
        if not current_paragraph:
            return False
            
        # Patrones que indican nuevo párrafo
        patterns = [
            r'^[IVXLCDM]+\.',  # Números romanos
            r'^\d+\.',         # Números con punto
            r'^\d+-\)',        # Números con paréntesis
            r'^[A-Z][A-Z\s]{5,}$',  # Títulos en mayúsculas
            r'^Artículo',      # Inicio de artículo
            r'^Sección',       # Inicio de sección
            r'^CAPÍTULO',      # Inicio de capítulo
        ]
        
        for pattern in patterns:
            if re.match(pattern, line, re.IGNORECASE):
                return True
                
        # Si la línea anterior termina con punto y esta empieza con mayúscula
        if current_paragraph:
            last_line = current_paragraph[-1]
            if last_line.endswith('.') and line and line[0].isupper():
                return True
                
        return False

    def _split_into_paragraphs_by_sentences(self, text: str) -> List[str]:
        """Divide texto en párrafos basados en oraciones cuando no hay saltos de línea claros."""
        sentences = self._split_into_sentences(text)
        paragraphs = []
        current_para = []
        current_word_count = 0
        
        for sentence in sentences:
            sentence_words = len(sentence.split())
            
            # Si agregar esta oración haría el párrafo muy grande, empezar nuevo
            if current_word_count + sentence_words > 200 and current_para:
                paragraphs.append(' '.join(current_para))
                current_para = [sentence]
                current_word_count = sentence_words
            else:
                current_para.append(sentence)
                current_word_count += sentence_words
                
        if current_para:
            paragraphs.append(' '.join(current_para))
            
        return paragraphs

    def _split_into_sentences(self, text: str) -> List[str]:
        """División robusta de oraciones."""
        if not text:
            return []

        # Patrón mejorado para división de oraciones
        sentence_endings = r'(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=[.!?])\s+(?=[A-Z¿¡])'
        sentences = re.split(sentence_endings, text)
        
        # Filtrar oraciones válidas
        valid_sentences = []
        for sentence in sentences:
            sentence = sentence.strip()
            words = sentence.split()
            
            if (sentence and 
                len(words) >= 2 and 
                not sentence.isdigit() and
                not all(len(w) == 1 for w in words)):
                valid_sentences.append(sentence)
                
        return valid_sentences or [text]

    def create_chunks_from_paragraphs(self, text: str, book: str, page: int) -> List[Dict]:
        """
        Crea chunks a partir de párrafos detectados, aplicando las reglas de unión y división.
        """
        # El texto ya pasa por remove_headers_footers dentro de clean_text
        cleaned_text = self.clean_text(text)
        paragraphs = self.detect_paragraphs(cleaned_text)
        
        logger.info(f"📊 Párrafos detectados: {len(paragraphs)} en {book} página {page}")

        # Primera pasada: unir párrafos pequeños
        merged_paragraphs = self._merge_small_paragraphs(paragraphs)
        
        # Segunda pasada: dividir párrafos grandes
        final_chunks = []
        chunk_index = 0
        
        for paragraph in merged_paragraphs:
            word_count = len(paragraph.split())
            
            if word_count > self.config['max_chunk_words']:
                # Dividir párrafo grande
                sub_chunks = self._split_large_paragraph(paragraph)
                for sub_chunk in sub_chunks:
                    chunk_dict = self._create_chunk_dict(
                        sub_chunk, book, page, chunk_index
                    )
                    final_chunks.append(chunk_dict)
                    chunk_index += 1
            else:
                # Usar párrafo como está
                chunk_dict = self._create_chunk_dict(
                    paragraph, book, page, chunk_index
                )
                final_chunks.append(chunk_dict)
                chunk_index += 1

        logger.info(f"✅ Chunks finales creados: {len(final_chunks)}")
        return final_chunks

    def _merge_small_paragraphs(self, paragraphs: List[str]) -> List[str]:
        """Une párrafos pequeños según las reglas especificadas."""
        if not paragraphs:
            return []

        merged = []
        current_chunk = []
        current_word_count = 0

        for paragraph in paragraphs:
            paragraph_words = len(paragraph.split())
            
            # Si el párrafo actual es muy pequeño, unirlo con el siguiente
            if current_word_count < self.config['min_chunk_words']:
                current_chunk.append(paragraph)
                current_word_count += paragraph_words
            else:
                # El chunk actual ya tiene suficiente tamaño, guardarlo
                if current_chunk:
                    merged.append(' '.join(current_chunk))
                
                # Iniciar nuevo chunk
                current_chunk = [paragraph]
                current_word_count = paragraph_words

        # Procesar el último chunk
        if current_chunk:
            merged.append(' '.join(current_chunk))

        return merged

    def _split_large_paragraph(self, paragraph: str) -> List[str]:
        """
        Divide párrafos grandes buscando el punto de división óptimo.
        """
        words = paragraph.split()
        total_words = len(words)
        
        if total_words <= self.config['max_chunk_words']:
            return [paragraph]

        # Calcular punto de división ideal (mitad)
        split_point = total_words // 2
        
        # Buscar el mejor punto de división
        best_split = self._find_optimal_split_point(paragraph, split_point)
        
        if best_split == -1:
            # Fallback: división simple por la mitad
            mid = total_words // 2
            part1 = ' '.join(words[:mid])
            part2 = ' '.join(words[mid:])
            return [part1, part2]
        
        # Dividir en el punto óptimo encontrado
        part1 = paragraph[:best_split].strip()
        part2 = paragraph[best_split:].strip()
        
        # Verificar si las partes necesitan más división
        result = []
        for part in [part1, part2]:
            if len(part.split()) > self.config['max_chunk_words']:
                result.extend(self._split_large_paragraph(part))
            else:
                result.append(part)
                
        return result

    def _find_optimal_split_point(self, text: str, ideal_position: int) -> int:
        """
        Encuentra el punto óptimo para dividir un texto largo.
        Busca en este orden: punto, punto y coma, coma.
        """
        # Buscar puntos cerca de la posición ideal
        sentences = self._split_into_sentences(text)
        if len(sentences) <= 1:
            return -1

        # Calcular posiciones acumuladas
        positions = []
        current_pos = 0
        
        for sentence in sentences:
            end_pos = current_pos + len(sentence)
            positions.append((current_pos, end_pos, sentence))
            current_pos = end_pos + 1  # +1 por el espacio

        # Buscar la oración más cercana al punto ideal
        words = text.split()
        ideal_char_pos = len(' '.join(words[:ideal_position]))
        
        best_distance = float('inf')
        best_split_pos = -1
        
        for start_pos, end_pos, sentence in positions:
            # Calcular distancia desde el final de la oración al punto ideal
            distance = abs(end_pos - ideal_char_pos)
            
            if distance < best_distance and end_pos < len(text) - 10:  # Evitar cortar al final
                best_distance = distance
                best_split_pos = end_pos

        return best_split_pos

    def _create_chunk_dict(self, text: str, book: str, page: int, chunk_index: int) -> Dict:
        """Crea el diccionario de chunk con toda la metadata necesaria."""
        word_count = len(text.split())
        
        # Generar ID único
        content_hash = hashlib.md5(
            f"{book}_{page}_{chunk_index}_{text[:50]}".encode()
        ).hexdigest()[:8]
        
        unique_id = f"{content_hash}_{book}_p{page}_c{chunk_index}"

        return {
            'text': text,
            'book': book,
            'page': page,
            'chunk_id': unique_id,
            'word_count': word_count,
            'chunk_index': chunk_index,
            'size_category': self._get_size_category(word_count)
        }

    def _get_size_category(self, word_count: int) -> str:
        """Categoriza el chunk por tamaño."""
        if word_count < 80:
            return 'small'
        elif word_count < 180:
            return 'medium'
        elif word_count < 300:
            return 'large'
        return 'x-large'

    # Métodos de compatibilidad
    def create_semantic_chunks(self, text: str, book: str, page: int) -> List[Dict]:
        """Alias para mantener compatibilidad."""
        return self.create_chunks_from_paragraphs(text, book, page)

    def process_text_semantic(self, text: str, book: str, page: int) -> List[Dict]:
        """Alias para mantener compatibilidad."""
        return self.create_chunks_from_paragraphs(text, book, page)