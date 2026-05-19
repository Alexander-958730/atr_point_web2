import sqlite3

conn = sqlite3.connect('db.sqlite3')
cursor = conn.cursor()
cursor.execute("PRAGMA table_info(ventas)")
print("Columnas en tabla ventas:")
for col in cursor.fetchall():
    print("  - " + col[1])
conn.close()