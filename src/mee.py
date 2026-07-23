from src.database_manager import DatabaseManager


manager = DatabaseManager()
status = manager.check_database_status()

print("=== TABLAS ENCONTRADAS ===")
for t in status["tables"]:
    print(f"- {t}")

print("\n=== COLUMNAS POR TABLA ===")
for table, columns in status["schema"].items():
    print(f"\nTabla: {table}")
    for c in columns:
        print(f"  • {c}")

print("\n=== REGISTROS POR TABLA ===")
for table, count in status["rows_per_table"].items():
    print(f"- {table}: {count} registros")
