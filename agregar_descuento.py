import sqlite3

conn = sqlite3.connect('db.sqlite3')
cursor = conn.cursor()

try:
    cursor.execute("ALTER TABLE clientes ADD COLUMN descuento REAL DEFAULT 0")
    conn.commit()
    print("✅ Campo descuento agregado correctamente a la tabla clientes")
except Exception as e:
    print("Error: " + str(e))

# Verificar que se agregó
cursor.execute("PRAGMA table_info(clientes)")
print("\nColumnas en clientes:")
for col in cursor.fetchall():
    print("  - " + col[1])

conn.close()