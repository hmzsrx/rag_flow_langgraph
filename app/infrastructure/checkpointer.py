"""LangGraph checkpoint persistence."""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

logger = logging.getLogger(__name__)


@dataclass
class CheckpointerHandle:
    """Owns the SQLite connection behind ``SqliteSaver``."""

    saver: SqliteSaver
    connection: sqlite3.Connection

    def delete_thread(self, thread_id: str) -> None:
        if not thread_id or not thread_id.strip():
            raise ValueError("thread_id is required.")
        self.saver.delete_thread(thread_id)

    def healthcheck(self) -> bool:
        try:
            self.connection.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            logger.exception("Checkpoint database healthcheck failed")
            return False

    def close(self) -> None:
        self.connection.close()


def create_checkpointer(db_path: Path) -> CheckpointerHandle:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(
        str(db_path),
        check_same_thread=False,
        timeout=5.0,
    )
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA busy_timeout=5000")

    saver = SqliteSaver(connection)
    saver.setup()
    logger.info("Checkpoint database ready at %s", db_path)
    return CheckpointerHandle(saver=saver, connection=connection)
