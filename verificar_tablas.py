import sqlite3

conn = sqlite3.connect('db.sqlite3')
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
print("Todas las tablas:")
for table in cursor.fetchall():
    print("  - " + table[0])
conn.close()