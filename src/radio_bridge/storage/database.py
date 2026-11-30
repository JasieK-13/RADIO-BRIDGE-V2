"""Local storage for settings and explicitly synthetic events."""
import json
import sqlite3
from pathlib import Path

class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT NOT NULL, data TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS records_category ON records(category, id);
            """)

    def connect(self):
        from contextlib import contextmanager
        @contextmanager
        def connection():
            db = sqlite3.connect(self.path, timeout=5)
            try:
                with db:
                    yield db
            finally:
                db.close()
        return connection()

    @staticmethod
    def setting(db, key, default):
        row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    @staticmethod
    def set_setting(db, key, value):
        db.execute("INSERT INTO settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                   (key, json.dumps(value)))

    @staticmethod
    def add(db, category, payload):
        cur = db.execute("INSERT INTO records(category,data) VALUES (?,?)", (category, json.dumps(payload)))
        db.execute("DELETE FROM records WHERE category=? AND id NOT IN (SELECT id FROM records WHERE category=? ORDER BY id DESC LIMIT 100)",
                   (category, category))
        return cur.lastrowid

    @staticmethod
    def list(db, category):
        rows = db.execute("SELECT id,data FROM records WHERE category=? ORDER BY id DESC LIMIT 100", (category,))
        return [{"id": row[0], **json.loads(row[1])} for row in rows]
