import sqlite3

conn = sqlite3.connect("database.db")
c = conn.cursor()

c.execute("SELECT title, x, y FROM items")
print(c.fetchall())
