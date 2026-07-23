# tests/test_extract_page_text_advanced.py
import sys
import os

# Agregar el directorio src al path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from unittest.mock import MagicMock
from src.processing_pipeline import ProcessingPipeline  # si tu clase está ahí
from config import Config

def test_extract_page_text_advanced():
    """Prueba el método _extract_page_text_advanced con diferentes escenarios."""
    print("🧪 PROBANDO _extract_page_text_advanced ...")

    try:
        # Instanciar el pipeline (o el módulo que contiene el método)
        pipeline = ProcessingPipeline()
        extractor = pipeline.pdf_processor  # Suponiendo que el método pertenece aquí

        # --- Caso 1: extracción básica suficiente ---
        print("\n📄 CASO 1: Texto básico suficiente")
        page_basic = MagicMock()
        page_basic.extract_text.return_value = "Este es un texto de prueba suficientemente largo para pasar el umbral de 50 caracteres. dsadasda  adsdas a das ada dasa "
        result_basic = extractor._extract_page_text_advanced(page_basic, {})
        print(f"Resultado: '{result_basic}'")
        assert result_basic == "Este es un texto de prueba suficientemente largo para pasar el umbral de 50 caracteres. dsadasda  adsdas a das ada dasa "

        # --- Caso 2: texto corto → usa layout=True ---
        print("\n📄 CASO 2: Texto corto, mejora con layout")
        page_layout = MagicMock()

        def fake_extract_text(*args, **kwargs):
            layout = kwargs.get("layout", False)
            return "abc" if not layout else "Texto con layout extendido"

        page_layout.extract_text.side_effect = fake_extract_text
        result_layout = extractor._extract_page_text_advanced(page_layout, {})
        print(f"Resultado: '{result_layout}'")
        assert result_layout == "Texto con layout extendido"


        # --- Caso 3: sin texto → usa page.chars ---
        print("\n📄 CASO 3: Sin texto, recurre a chars")
        page_chars = MagicMock()
        page_chars.extract_text.side_effect = [None, None]
        page_chars.chars = [{'text': 'H'}, {'text': 'o'}, {'text': 'l'}, {'text': 'a'}]
        result_chars = extractor._extract_page_text_advanced(page_chars, {})
        print(f"Resultado: '{result_chars}'")
        assert result_chars == "H o l a"

        # --- Caso 4: excepción en extract_text ---
        print("\n📄 CASO 4: extract_text lanza excepción (manejo seguro)")
        page_error = MagicMock()
        page_error.extract_text.side_effect = Exception("Error interno simulado")
        result_error = extractor._extract_page_text_advanced(page_error, {})
        print(f"Resultado: '{result_error}' (esperado vacío)")
        assert result_error == ""

        print("\n✅ TODOS LOS ESCENARIOS PASARON CORRECTAMENTE ✅")

    except AssertionError as ae:
        print(f"❌ Falló un caso de prueba: {ae}")
        import traceback; traceback.print_exc()
    except Exception as e:
        print(f"❌ Error inesperado: {e}")
        import traceback; traceback.print_exc()


if __name__ == "__main__":
    test_extract_page_text_advanced()
