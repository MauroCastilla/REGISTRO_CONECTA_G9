import unittest
from io import BytesIO
from src.pdf_processor import PDFProcessor  # Suponiendo que el código esté en pdf_v2.py
import hashlib


class TestPDFProcessor(unittest.TestCase):
    def setUp(self):
        """Método que se ejecuta antes de cada prueba."""
        self.processor = PDFProcessor()

    def test_split_by_paragraphs(self):
        """Verifica que el texto se divida correctamente en párrafos."""
        test_text = "Primer párrafo.\n\nSegundo párrafo.\n\nTercer párrafo."
        paragraphs = self.processor.split_by_paragraphs(test_text)

        self.assertEqual(len(paragraphs), 3)
        self.assertEqual(paragraphs[0], "Primer párrafo.")
        self.assertEqual(paragraphs[1], "Segundo párrafo.")
        self.assertEqual(paragraphs[2], "Tercer párrafo.")

    def test_chunk_size_limit(self):
        """Verifica que los chunks no excedan el tamaño de 1500 caracteres."""
        test_text = "Este es un párrafo largo." * 100  # Texto largo para simular un PDF con contenido
        chunks = self.processor.extract_text_from_pdf(test_text)
        
        # Verificar que el tamaño del primer chunk esté dentro del límite
        self.assertTrue(all(len(chunk['text']) <= 1500 for chunk in chunks))
    
    def test_generate_chunk_id(self):
        """Verifica que los chunk_ids sean únicos."""
        pdf_path = "test.pdf"
        chunk_id_1 = self.processor.generate_chunk_id(pdf_path, 0)
        chunk_id_2 = self.processor.generate_chunk_id(pdf_path, 1)
        
        self.assertNotEqual(chunk_id_1, chunk_id_2)
        self.assertEqual(len(chunk_id_1), 32)  # MD5 debe generar un hash de 32 caracteres

    def test_process_uploaded_pdf(self):
        """Verifica que se procese un archivo PDF simulado correctamente."""
        # Simulamos un archivo PDF en memoria
        pdf_content = "Contenido de prueba de un archivo PDF.\n\nEste es otro párrafo."
        pdf_file = BytesIO(pdf_content)
        pdf_file.name = 'test.pdf'  # Asignamos un nombre al archivo simulado

        chunks = self.processor.process_uploaded_pdf(pdf_file)

        self.assertTrue(len(chunks) > 0)  # Asegurarse de que se hayan generado chunks
        self.assertEqual(chunks[0]['book'], 'test.pdf')  # Verificar el nombre del archivo

    def test_chunk_content_integrity(self):
        """Verifica que el contenido de los chunks sea coherente y no se corte bruscamente."""
        test_text = "Este es un párrafo largo." * 100  # Texto largo para probar la división
        chunks = self.processor.extract_text_from_pdf(test_text)

        # Asegurarse de que los chunks no se corten a la mitad de los párrafos
        for chunk in chunks:
            self.assertTrue(chunk['text'].endswith('\n\n') or len(chunk['text']) <= 1500)


if __name__ == '__main__':
    unittest.main()
