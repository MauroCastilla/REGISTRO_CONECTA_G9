# tests/test_real_world_chunking.py
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.text_processor import TextProcessor

def test_with_real_legal_text():
    """Test con texto legal real más extenso"""
    processor = TextProcessor()
    
    # Texto más extenso y realista
    real_legal_text = """
    ACUERDO PLENARIO N° 287-2024
    El Tribunal Registral, en sesión extraordinaria realizada el 29 de abril de 2024,
    considera que cuando se varíe un precedente y el nuevo criterio no sea favorable 
    al administrado, el nuevo criterio será aplicable únicamente a los títulos cuyos 
    asientos de presentación sean posteriores a la publicación del nuevo precedente.
    
    Por tanto, se establece que los efectos de la modificación de criterio no tienen 
    carácter retroactivo. Esta disposición busca proteger la seguridad jurídica y 
    la confianza legítima de los administrados en los criterios previamente establecidos.
    
    Asimismo, se precisa que cuando una persona jurídica o natural manifiesta contar 
    con autorización para instalación de línea de transmisión electroducto, dicha 
    manifestación por sí sola no constituye un acto inscribible en el Registro de 
    Concesiones. Se requiere la presentación del título habilitante correspondiente 
    que acredite de manera fehaciente la autorización otorgada por la entidad competente.
    
    En consecuencia, los registradores deberán observar toda solicitud que pretenda 
    inscribir únicamente la manifestación de contar con autorización, sin adjuntar 
    el instrumento que la acredite formalmente. Dicha observación deberá ser fundada 
    y notificada al interesado en el plazo establecido por el reglamento.
    
    Adicionalmente, se establece que en caso de controversia sobre la procedencia 
    de la observación, el interesado podrá interponer los recursos administrativos 
    correspondientes, sin perjuicio de las acciones judiciales a que hubiere lugar.
    
    El presente acuerdo entrará en vigencia a partir del día siguiente de su 
    publicación en el diario oficial, debiendo ser aplicado por todas las oficinas 
    registrales a nivel nacional de manera uniforme y consistentemente.
    """
    
    print("🧪 TEST CON TEXTO LEGAL REAL EXTENSO")
    print("=" * 60)
    
    chunks = processor.create_semantic_chunks(real_legal_text, "acuerdo_287_2024", 1)
    
    print(f"📊 RESULTADOS:")
    print(f"Chunks generados: {len(chunks)}")
    
    total_words = 0
    for i, chunk in enumerate(chunks):
        total_words += chunk['word_count']
        print(f"\n🔹 Chunk {i+1}:")
        print(f"   ID: {chunk['chunk_id']}")
        print(f"   Tipo: {chunk['type']}")
        print(f"   Tamaño: {chunk['word_count']} palabras")
        print(f"   Oraciones: {chunk['sentence_count']}")
        print(f"   Categoría: {chunk['chunk_size_category']}")
        print(f"   Calidad: {chunk['quality_score']}/1.0")
        print(f"   Texto: {chunk['text'][:10000]}...")
    
    print(f"\n📈 ESTADÍSTICAS:")
    print(f"   Total palabras: {total_words}")
    print(f"   Promedio por chunk: {total_words/len(chunks):.1f} palabras")
    
    metrics = processor.get_quality_metrics()
    print(f"   Chunks semánticos: {metrics['semantic_chunks']}/{len(chunks)}")
    
    return chunks

def test_chunking_consistency():
    """Test de consistencia con múltiples textos"""
    processor = TextProcessor()
    
    test_cases = [
        {
            "name": "Texto corto conciso",
            "text": "El registrador observó la solicitud por falta de documentación. El interesado puede apelar.",
            "expected_chunks": 1
        },
        {
            "name": "Texto medio con estructura",
            "text": """
            Acuerdo 288-2024. Sesión del 30 de mayo. Se aprobó por unanimidad.
            El criterio establece que la prescripción adquisitiva de dominio requiere
            posesión continua y pacífica. Los documentos deben acreditar el tiempo.
            """,
            "expected_chunks": 1
        },
        {
            "name": "Texto largo complejo",
            "text": """
            CONSIDERANDO: Que el artículo 25 del reglamento establece los requisitos.
            Por tanto, se resuelve: Primero, aprobar el presente criterio. Segundo,
            notificar a todas las oficinas. Tercero, publicar en el diario oficial.
            Además, se establece que los casos pendientes se resolverán conforme al
            nuevo criterio. Finalmente, se derogan las disposiciones contrarias.
            """,
            "expected_chunks": "1-2"  # Rango esperado
        }
    ]
    
    print("\n🧪 TEST DE CONSISTENCIA")
    print("=" * 60)
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n📝 Caso {i}: {test_case['name']}")
        chunks = processor.create_semantic_chunks(test_case['text'], f"test_{i}", 1)
        
        print(f"   Chunks generados: {len(chunks)}")
        print(f"   Esperados: {test_case['expected_chunks']}")
        
        # Verificar calidad
        avg_quality = sum(chunk['quality_score'] for chunk in chunks) / len(chunks)
        print(f"   Calidad promedio: {avg_quality:.2f}/1.0")
        
        processor.reset_metrics()

if __name__ == "__main__":
    test_with_real_legal_text()
    test_chunking_consistency()