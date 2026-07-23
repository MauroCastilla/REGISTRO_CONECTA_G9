import os
import sqlite3
from typing import Any, Dict


def check_database_status(self) -> Dict[str, Any]:
    """Verifica el estado de la base de datos y datos existentes"""
    try:
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Verificar si hay libros en la base de datos
        cursor.execute('SELECT COUNT(*) FROM books WHERE status = "processed"')
        book_count = cursor.fetchone()[0]
        
        # Verificar estadísticas
        cursor.execute('SELECT COUNT(*) FROM statistics')
        stats_count = cursor.fetchone()[0]
        
        # Verificar tablas existentes
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        conn.close()
        
        return {
            'database_exists': os.path.exists(self.db_path),
            'tables': [table[0] for table in tables],
            'total_books': book_count,
            'has_statistics': stats_count > 0,
            'db_path': self.db_path
        }
        
    except Exception as e:
        return {"error": str(e), "db_path": self.db_path}