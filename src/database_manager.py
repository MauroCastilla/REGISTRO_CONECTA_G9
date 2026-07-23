# src/database_manager.py
import sqlite3
import os
from typing import List, Dict, Any
from datetime import datetime
from config import Config

class DatabaseManager:
    """Gestor simplificado de base de datos para metadatos de libros"""
    
    def __init__(self):
        # Usar el mismo directorio de ChromaDB
        self.db_path = os.path.join(Config.CHROMA_DIR, "books_metadata.db")
        self._init_database()
    
    def _init_database(self):
        """Inicializa la base de datos SQLite con estructura optimizada"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Tabla de libros
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                book_id TEXT UNIQUE NOT NULL,
                book_name TEXT NOT NULL,
                file_path TEXT,
                total_pages INTEGER DEFAULT 0,
                total_chunks INTEGER DEFAULT 0,
                file_size_mb REAL DEFAULT 0,
                processing_time_seconds REAL DEFAULT 0,
                chunk_quality_score REAL DEFAULT 0,
                processed_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT DEFAULT 'processed'
            )
        ''')
        
        # Tabla de estadísticas
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS statistics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date DATE UNIQUE NOT NULL,
                total_books INTEGER DEFAULT 0,
                total_chunks INTEGER DEFAULT 0,
                total_pages INTEGER DEFAULT 0,
                storage_size_mb REAL DEFAULT 0
            )
        ''')
        
        # Índices para mejor performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_books_status ON books(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_books_date ON books(processed_date)')
        
        conn.commit()
        conn.close()
    
    def check_database_status(self) -> Dict[str, Any]:
        """Verifica el estado de la base, tablas, columnas y cantidad de datos"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            # Obtener todas las tablas
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables_raw = cursor.fetchall()
            tables = [t[0] for t in tables_raw]

            # Obtener columnas y cantidad de filas de cada tabla
            schema = {}
            row_counts = {}

            for table in tables:
                # Columnas
                cursor.execute(f"PRAGMA table_info({table})")
                columns = cursor.fetchall()
                schema[table] = [col[1] for col in columns]  # col[1] = nombre de columna

                # Cantidad de filas
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                row_counts[table] = cursor.fetchone()[0]

            conn.close()

            return {
                "database_exists": os.path.exists(self.db_path),
                "db_path": self.db_path,
                "tables": tables,
                "schema": schema,
                "rows_per_table": row_counts
            }

        except Exception as e:
            return {"error": str(e), "db_path": self.db_path}



    def register_book(self, book_data: Dict[str, Any]) -> Dict[str, Any]:
        """Registra o actualiza un libro en la base de datos"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO books 
                (book_id, book_name, file_path, total_pages, total_chunks, 
                 file_size_mb, processing_time_seconds, chunk_quality_score, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                book_data['book_id'],
                book_data['book_name'],
                book_data.get('file_path'),
                book_data.get('total_pages', 0),
                book_data.get('total_chunks', 0),
                book_data.get('file_size_mb', 0),
                book_data.get('processing_time_seconds', 0),
                book_data.get('chunk_quality_score', 0),
                book_data.get('status', 'processed')
            ))
            
            # Actualizar estadísticas del día
            self._update_daily_stats(cursor)
            
            conn.commit()
            conn.close()
            
            return {"success": True, "book_id": book_data['book_id']}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def _update_daily_stats(self, cursor):
        """Actualiza las estadísticas del día actual"""
        today = datetime.now().date()
        
        cursor.execute('''
            SELECT 
                COUNT(*) as total_books,
                SUM(total_chunks) as total_chunks,
                SUM(total_pages) as total_pages,
                SUM(file_size_mb) as storage_size
            FROM books 
            WHERE status = 'processed'
        ''')
        
        stats = cursor.fetchone()
        
        cursor.execute('''
            INSERT OR REPLACE INTO statistics 
            (date, total_books, total_chunks, total_pages, storage_size_mb)
            VALUES (?, ?, ?, ?, ?)
        ''', (today, stats[0], stats[1], stats[2], stats[3]))
    
    def get_book_stats(self) -> Dict[str, Any]:
        """Obtiene estadísticas de todos los libros"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT 
                    COUNT(*) as total_books,
                    SUM(total_chunks) as total_chunks,
                    SUM(total_pages) as total_pages,
                    AVG(chunk_quality_score) as avg_quality,
                    SUM(file_size_mb) as total_size_mb
                FROM books
                WHERE status = 'processed'
            ''')
            
            result = cursor.fetchone()
            conn.close()
            
            return {
                'total_books': result[0] or 0,
                'total_chunks': result[1] or 0,
                'total_pages': result[2] or 0,
                'avg_quality_score': round(result[3] or 0, 2),
                'total_storage_mb': round(result[4] or 0, 2)
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def get_books_list(self, limit: int = 50) -> List[Dict]:
        """Obtiene lista de todos los libros procesados"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT book_id, book_name, total_pages, total_chunks, 
                       processed_date, chunk_quality_score
                FROM books 
                WHERE status = 'processed'
                ORDER BY processed_date DESC
                LIMIT ?
            ''', (limit,))
            
            books = []
            for row in cursor.fetchall():
                books.append({
                    'book_id': row[0],
                    'book_name': row[1],
                    'total_pages': row[2],
                    'total_chunks': row[3],
                    'processed_date': row[4],
                    'quality_score': row[5]
                })
            
            conn.close()
            return books
            
        except Exception as e:
            print(f"Error obteniendo lista de libros: {e}")
            return []
    
    def get_book_detail(self, book_id: str) -> Dict[str, Any]:
        """Obtiene detalles específicos de un libro"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM books WHERE book_id = ?
            ''', (book_id,))
            
            row = cursor.fetchone()
            conn.close()
            
            if not row:
                return {"error": "Libro no encontrado"}
            
            return {
                "book_id": row[1],
                "book_name": row[2],
                "file_path": row[3],
                "total_pages": row[4],
                "total_chunks": row[5],
                "file_size_mb": row[6],
                "processing_time": row[7],
                "quality_score": row[8],
                "processed_date": row[9],
                "status": row[10]
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def delete_book(self, book_id: str) -> Dict[str, Any]:
        """Elimina un libro de la base de datos"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('DELETE FROM books WHERE book_id = ?', (book_id,))
            conn.commit()
            conn.close()
            
            return {"success": True, "book_id": book_id}
            
        except Exception as e:
            return {"success": False, "error": str(e)}