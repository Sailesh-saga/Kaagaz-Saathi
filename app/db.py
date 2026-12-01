import sqlite3, os
SCHEMA = """
CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY, name TEXT, category TEXT, text TEXT, analysis TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, doc_id INTEGER, title TEXT, done INTEGER DEFAULT 0, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY, title TEXT, due_at TEXT, priority TEXT DEFAULT 'medium', done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS chat(id INTEGER PRIMARY KEY, doc_id INTEGER, role TEXT, content TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
"""
def conn():
    c = sqlite3.connect(os.environ.get("DB_PATH", "kaagaz.db")); c.row_factory = sqlite3.Row; return c
def init():
    with conn() as c: c.executescript(SCHEMA)
def q(sql, args=(), one=False):
    with conn() as c:
        rows = [dict(r) for r in c.execute(sql, args).fetchall()]
    return (rows[0] if rows else None) if one else rows
def ex(sql, args=()):
    with conn() as c: return c.execute(sql, args).lastrowid
