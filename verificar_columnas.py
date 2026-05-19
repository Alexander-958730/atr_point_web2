import sqlite3

conn = sqlite3.connect('db.sqlite3')
cursor = conn.cursor()
cursor.execute("PRAGMA table_info(pos_clientes)")

print("Columnas en pos_clientes:")
for col in cursor.fetchall():
    print(col[1])

conn.close()