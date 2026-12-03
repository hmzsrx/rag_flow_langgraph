"""SQLite repository for chat metadata and sources.

The schema is intentionally unchanged from the original ``thread_store``
module, so existing ``app_state.sqlite`` files keep working.
"""

from __future__ import annotations

import logging
import sqlite3
import uuid
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from app.core.models import ThreadRecord

logger = logging.getLogger(__name__)

DEFAULT_TITLE = "New chat"


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _to_record(row: sqlite3.Row) -> ThreadRecord:
    return ThreadRecord(
        thread_id=row["thread_id"],
        title=row["title"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class ThreadRepository:
    """Persistence boundary for threads and their ingested sources."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = Path(db_path)

    def initialize(self) -> None:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as conn, conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS threads (
                    thread_id  TEXT PRIMARY KEY,
                    title      TEXT NOT NULL DEFAULT 'New chat',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS thread_sources (
                    thread_id  TEXT NOT NULL,
                    source     TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (thread_id, source)
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_threads_updated "
                "ON threads(updated_at DESC)"
            )

    def healthcheck(self) -> bool:
        try:
            with closing(self._connect()) as conn:
                conn.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            logger.exception("Thread database healthcheck failed")
            return False

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self._db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    @staticmethod
    def _validate(thread_id: str) -> None:
        if not thread_id or not thread_id.strip():
            raise ValueError("thread_id is required.")

    def create(self, title: str = DEFAULT_TITLE) -> ThreadRecord:
        thread_id = str(uuid.uuid4())
        now = _now()
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT INTO threads (thread_id, title, created_at, updated_at) "
                "VALUES (?, ?, ?, ?)",
                (thread_id, title or DEFAULT_TITLE, now, now),
            )
        return ThreadRecord(
            thread_id=thread_id,
            title=title or DEFAULT_TITLE,
            created_at=now,
            updated_at=now,
        )

    def ensure(self, thread_id: str, title: str = DEFAULT_TITLE) -> ThreadRecord:
        self._validate(thread_id)
        now = _now()
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT OR IGNORE INTO threads "
                "(thread_id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (thread_id, title or DEFAULT_TITLE, now, now),
            )
        record = self.get(thread_id)
        if record is None:  # pragma: no cover - defensive
            raise RuntimeError("Thread could not be created.")
        return record

    def get(self, thread_id: str) -> ThreadRecord | None:
        self._validate(thread_id)
        with closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT * FROM threads WHERE thread_id = ?",
                (thread_id,),
            ).fetchone()
        return _to_record(row) if row else None

    def list_threads(self, limit: int = 50) -> list[ThreadRecord]:
        if limit <= 0:
            raise ValueError("limit must be greater than zero.")
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT * FROM threads ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [_to_record(row) for row in rows]

    def touch(self, thread_id: str, title: str | None = None) -> None:
        self._validate(thread_id)
        now = _now()
        with closing(self._connect()) as conn, conn:
            if title:
                conn.execute(
                    """
                    UPDATE threads
                    SET updated_at = ?,
                        title = CASE WHEN title = ? THEN ? ELSE title END
                    WHERE thread_id = ?
                    """,
                    (now, DEFAULT_TITLE, title, thread_id),
                )
            else:
                conn.execute(
                    "UPDATE threads SET updated_at = ? WHERE thread_id = ?",
                    (now, thread_id),
                )

    def add_source(self, thread_id: str, source: str) -> None:
        self._validate(thread_id)
        with closing(self._connect()) as conn, conn:
            conn.execute(
                "INSERT OR IGNORE INTO thread_sources "
                "(thread_id, source, created_at) VALUES (?, ?, ?)",
                (thread_id, source, _now()),
            )

    def list_sources(self, thread_id: str) -> list[str]:
        self._validate(thread_id)
        with closing(self._connect()) as conn:
            rows = conn.execute(
                "SELECT source FROM thread_sources WHERE thread_id = ? "
                "ORDER BY created_at",
                (thread_id,),
            ).fetchall()
        return [row["source"] for row in rows]

    def delete(self, thread_id: str) -> bool:
        self._validate(thread_id)
        with closing(self._connect()) as conn, conn:
            cursor = conn.execute(
                "DELETE FROM threads WHERE thread_id = ?",
                (thread_id,),
            )
            conn.execute(
                "DELETE FROM thread_sources WHERE thread_id = ?",
                (thread_id,),
            )
        return cursor.rowcount > 0
