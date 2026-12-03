"""Question-answering use case."""

from __future__ import annotations

import logging

from app.core.exceptions import AppError, ExternalServiceError, InvalidInputError
from app.core.models import QueryResult
from app.infrastructure.thread_repository import ThreadRepository
from app.workflow.graph import RagWorkflow

logger = logging.getLogger(__name__)


class QueryService:
    def __init__(
        self,
        repository: ThreadRepository,
        workflow: RagWorkflow,
    ) -> None:
        self._repository = repository
        self._workflow = workflow

    async def ask(
        self,
        question: str,
        thread_id: str,
        source: str | None = None,
        use_web_search: bool | None = None,
    ) -> QueryResult:
        question = question.strip()
        if not question:
            raise InvalidInputError("Question cannot be empty.")
        if not thread_id or not thread_id.strip():
            raise InvalidInputError("thread_id is required.")

        try:
            self._repository.ensure(thread_id)
        except ValueError as exc:
            raise InvalidInputError(str(exc)) from exc

        try:
            result = await self._workflow.answer(
                question=question,
                thread_id=thread_id,
                source=source,
                use_web_search=use_web_search,
            )
        except AppError:
            raise
        except ValueError as exc:
            raise InvalidInputError(str(exc)) from exc
        except Exception as exc:
            logger.exception(
                "Answer generation failed for thread %r",
                thread_id,
            )
            raise ExternalServiceError("The answer could not be generated.") from exc

        self._repository.touch(thread_id, title=question[:60])
        return result
