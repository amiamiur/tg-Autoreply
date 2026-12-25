"""История диалогов и паузы автоответа в SQLite."""
import sqlite3
import time


class Storage:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path)
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS messages(
                id INTEGER PRIMARY KEY, chat_id INTEGER, role TEXT, text TEXT);
            CREATE TABLE IF NOT EXISTS pauses(chat_id INTEGER PRIMARY KEY, until REAL);
            """
        )

    def add(self, chat_id: int, role: str, text: str) -> None:
        with self.db:
            self.db.execute(
                "INSERT INTO messages(chat_id, role, text) VALUES (?, ?, ?)",
                (chat_id, role, text),
            )

    def history(self, chat_id: int, limit: int = 10) -> list[dict]:
        rows = self.db.execute(
            "SELECT role, text FROM messages WHERE chat_id=? ORDER BY id DESC LIMIT ?",
            (chat_id, limit),
        ).fetchall()
        return [{"role": r, "content": t} for r, t in reversed(rows)]

    def clear(self, chat_id: int) -> None:
        with self.db:
            self.db.execute("DELETE FROM messages WHERE chat_id=?", (chat_id,))

    def pause(self, chat_id: int, seconds: float, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self.db:
            self.db.execute("REPLACE INTO pauses VALUES (?, ?)", (chat_id, now + seconds))

    def is_paused(self, chat_id: int, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        row = self.db.execute("SELECT until FROM pauses WHERE chat_id=?", (chat_id,)).fetchone()
        return bool(row and row[0] > now)
