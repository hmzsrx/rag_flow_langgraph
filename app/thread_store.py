import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone


DB_PATH = "app_state.sqlite"
DEFAULT_TITLE = "New chat"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect(db_path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str | None = None) -> None:
    with closing(_connect(db_path)) as conn, conn:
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


def create_thread(
    title: str = DEFAULT_TITLE,
    db_path: str | None = None,
) -> dict:
    init_db(db_path)
    thread_id = str(uuid.uuid4())
    now = _now()
    with closing(_connect(db_path)) as conn, conn:
        conn.execute(
            "INSERT INTO threads (thread_id, title, created_at, updated_at) "
            "VALUES (?, ?, ?, ?)",
            (thread_id, title or DEFAULT_TITLE, now, now),
        )
    return {
        "thread_id": thread_id,
        "title": title or DEFAULT_TITLE,
        "created_at": now,
        "updated_at": now,
    }


def ensure_thread(
    thread_id: str,
    title: str = DEFAULT_TITLE,
    db_path: str | None = None,
) -> dict:
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id is required.")

    init_db(db_path)
    now = _now()
    with closing(_connect(db_path)) as conn, conn:
        conn.execute(
            "INSERT OR IGNORE INTO threads "
            "(thread_id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (thread_id, title or DEFAULT_TITLE, now, now),
        )
    return get_thread(thread_id, db_path) or {}


def get_thread(thread_id: str, db_path: str | None = None) -> dict | None:
    init_db(db_path)
    with closing(_connect(db_path)) as conn:
        row = conn.execute(
            "SELECT * FROM threads WHERE thread_id = ?",
            (thread_id,),
        ).fetchone()
    return dict(row) if row else None


def list_threads(limit: int = 50, db_path: str | None = None) -> list[dict]:
    init_db(db_path)
    with closing(_connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT * FROM threads ORDER BY updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def touch_thread(
    thread_id: str,
    title: str | None = None,
    db_path: str | None = None,
) -> None:
    init_db(db_path)
    now = _now()

    with closing(_connect(db_path)) as conn, conn:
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


def add_source(
    thread_id: str,
    source: str,
    db_path: str | None = None,
) -> None:
    init_db(db_path)
    with closing(_connect(db_path)) as conn, conn:
        conn.execute(
            "INSERT OR IGNORE INTO thread_sources "
            "(thread_id, source, created_at) VALUES (?, ?, ?)",
            (thread_id, source, _now()),
        )


def list_sources(thread_id: str, db_path: str | None = None) -> list[str]:
    init_db(db_path)
    with closing(_connect(db_path)) as conn:
        rows = conn.execute(
            "SELECT source FROM thread_sources WHERE thread_id = ? "
            "ORDER BY created_at",
            (thread_id,),
        ).fetchall()
    return [row["source"] for row in rows]


def delete_thread(thread_id: str, db_path: str | None = None) -> bool:
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id is required.")

    init_db(db_path)
    with closing(_connect(db_path)) as conn, conn:
        cursor = conn.execute(
            "DELETE FROM threads WHERE thread_id = ?",
            (thread_id,),
        )
        conn.execute(
            "DELETE FROM thread_sources WHERE thread_id = ?",
            (thread_id,),
        )
    return cursor.rowcount > 0
