"""Thread lifecycle use cases."""

from __future__ import annotations

import logging

from app.core.exceptions import (
    ExternalServiceError,
    ThreadNotFoundError,
)
from app.core.models import ThreadRecord
from app.infrastructure.checkpointer import CheckpointerHandle
from app.infrastructure.thread_repository import ThreadRepository
from app.rag.vector_store import ChromaVectorStore
from app.workflow.graph import RagWorkflow

logger = logging.getLogger(__name__)


class ThreadService:
    def __init__(
        self,
        repository: ThreadRepository,
        vector_store: ChromaVectorStore,
        checkpointer: CheckpointerHandle,
        workflow: RagWorkflow,
    ) -> None:
        self._repository = repository
        self._vector_store = vector_store
        self._checkpointer = checkpointer
        self._workflow = workflow

    def create(self) -> ThreadRecord:
        return self._repository.create()

    def list_threads(self, limit: int = 50) -> list[ThreadRecord]:
        return self._repository.list_threads(limit=limit)

    def get(self, thread_id: str) -> ThreadRecord:
        record = self._repository.get(thread_id)
        if record is None:
            raise ThreadNotFoundError()
        return record

    async def messages(self, thread_id: str) -> list[dict]:
        self.get(thread_id)
        return await self._workflow.messages(thread_id)

    def delete(self, thread_id: str) -> None:
        self.get(thread_id)

        try:
            self._vector_store.delete_thread(thread_id)
        except Exception as exc:
            logger.exception("Failed to delete chunks for %r", thread_id)
            raise ExternalServiceError(
                "Failed to delete the thread's document chunks."
            ) from exc

        try:
            self._checkpointer.delete_thread(thread_id)
        except Exception as exc:
            logger.exception(
                "Failed to delete checkpoint state for %r",
                thread_id,
            )
            raise ExternalServiceError(
                "Failed to delete the thread's conversation state."
            ) from exc

        self._repository.delete(thread_id)
