"""What is in the kitchen, own recipes and what was cooked. One SQLite file."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import date
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS pantry(name TEXT PRIMARY KEY, soon INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS recipes(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, meals TEXT, minutes INTEGER,
    portions INTEGER, ingredients TEXT, steps TEXT, url TEXT);
CREATE TABLE IF NOT EXISTS cooked(key TEXT, day TEXT);
CREATE TABLE IF NOT EXISTS hidden(key TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS settings(name TEXT PRIMARY KEY, value TEXT);
"""


class Store:
    def __init__(self, path: Path | str, today=date.today):
        self.today, self.lock = today, threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(_SCHEMA)

    def close(self) -> None:
        with self.lock:
            self.db.close()

    def rows(self, sql: str, args=()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args)]

    def write(self, sql: str, args=()) -> int:
        with self.lock:
            return self.db.execute(sql, args).lastrowid

    def pantry(self) -> dict[str, bool]:
        return {r["name"]: bool(r["soon"]) for r in self.rows("SELECT * FROM pantry")}

    def put(self, names: list[str]) -> None:
        for name in names:
            self.write("INSERT OR IGNORE INTO pantry(name) VALUES(?)", (name,))

    def take(self, names: list[str]) -> None:
        for name in names:
            self.write("DELETE FROM pantry WHERE name=?", (name,))

    def soon(self, name: str, on: bool) -> None:
        self.write("UPDATE pantry SET soon=? WHERE name=?", (int(on), name))

    def basics(self, default: list[str]) -> list[str]:
        found = self.rows("SELECT value FROM settings WHERE name='basics'")
        return json.loads(found[0]["value"]) if found else list(default)

    def set_basics(self, names: list[str]) -> None:
        self.write("INSERT OR REPLACE INTO settings VALUES('basics', ?)", (json.dumps(names),))

    def salt(self) -> float:
        """Grams of salt added to a portion when the recipe says 'to taste'."""
        found = self.rows("SELECT value FROM settings WHERE name='salt'")
        return float(found[0]["value"]) if found else 1.0

    def set_salt(self, grams: float) -> None:
        self.write("INSERT OR REPLACE INTO settings VALUES('salt', ?)", (str(grams),))

    def add_recipe(self, r: dict) -> int:
        return self.write("INSERT INTO recipes(title, meals, minutes, portions, ingredients, steps, url) VALUES(?,?,?,?,?,?,?)",
                          tuple(r[k] for k in ("title", "meals", "minutes", "portions", "ingredients", "steps", "url")))

    def remove_recipe(self, number: int) -> None:
        self.write("DELETE FROM recipes WHERE id=?", (number,))
        self.write("DELETE FROM cooked WHERE key=?", (f"w{number}",))

    def cook(self, key: str) -> None:
        self.write("INSERT INTO cooked VALUES(?,?)", (key, self.today().isoformat()))

    def last_cooked(self) -> dict[str, str]:
        return {r["key"]: r["day"] for r in self.rows("SELECT key, max(day) AS day FROM cooked GROUP BY key")}

    def hidden(self) -> set[str]:
        return {r["key"] for r in self.rows("SELECT key FROM hidden")}

    def hide(self, key: str, on: bool) -> None:
        self.write("INSERT OR IGNORE INTO hidden VALUES(?)" if on else "DELETE FROM hidden WHERE key=?", (key,))
