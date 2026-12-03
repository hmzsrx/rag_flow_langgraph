"""Document ingestion use cases (PDF and webpage)."""

from __future__ import annotations

import logging
from collections.abc import Callable

from app.config import Settings
from app.core.exceptions import (
    AppError,
    DocumentTooLargeError,
    ExternalServiceError,
    InvalidInputError,
    UnsupportedDocumentError,
)
from app.core.models import IngestionResult
from app.infrastructure.thread_repository import ThreadRepository
from app.rag.vector_store import ChromaVectorStore

logger = logging.getLogger(__name__)

TEXT_PREVIEW_CHARS = 2000


class IngestionService:
    def __init__(
        self,
        settings: Settings,
        repository: ThreadRepository,
        vector_store: ChromaVectorStore,
        pdf_extractor: Callable[[bytes], str],
        url_extractor: Callable[[str], str],
    ) -> None:
        self._settings = settings
        self._repository = repository
        self._vector_store = vector_store
        self._pdf_extractor = pdf_extractor
        self._url_extractor = url_extractor

    def ingest_pdf(
        self,
        thread_id: str,
        filename: str,
        content: bytes,
    ) -> IngestionResult:
        self._validate_thread_id(thread_id)

        if not filename or not filename.lower().endswith(".pdf"):
            raise UnsupportedDocumentError("Please upload a PDF file.")
        if len(content) > self._settings.max_pdf_bytes:
            max_mb = self._settings.max_pdf_bytes // (1024 * 1024)
            raise DocumentTooLargeError(f"PDF size must be {max_mb} MB or less.")
        if not content.startswith(b"%PDF-"):
            raise UnsupportedDocumentError("Uploaded file is not a valid PDF.")

        self._repository.ensure(thread_id)

        text = self._pdf_extractor(content)
        source = f"pdf:{filename}"
        chunks_stored = self._store_text(text, source, thread_id)

        self._repository.add_source(thread_id, source)
        self._repository.touch(thread_id, title=filename)

        return IngestionResult(
            source=source,
            thread_id=thread_id,
            characters_extracted=len(text),
            chunks_stored=chunks_stored,
            text_preview=text[:TEXT_PREVIEW_CHARS],
            message="PDF text extracted and stored in the RAG system.",
        )

    def ingest_url(self, thread_id: str, url: str) -> IngestionResult:
        self._validate_thread_id(thread_id)
        self._repository.ensure(thread_id)

        try:
            text = self._url_extractor(url)
        except AppError:
            raise
        except Exception as exc:
            logger.exception("Webpage extraction failed for %r", url)
            raise ExternalServiceError("Webpage processing failed.") from exc

        chunks_stored = self._store_text(text, url, thread_id)

        self._repository.add_source(thread_id, url)
        self._repository.touch(thread_id, title=url[:60])

        return IngestionResult(
            source=url,
            thread_id=thread_id,
            characters_extracted=len(text),
            chunks_stored=chunks_stored,
            text_preview=text[:TEXT_PREVIEW_CHARS],
            message="Webpage text extracted and stored in the RAG system.",
        )

    def _store_text(self, text: str, source: str, thread_id: str) -> int:
        try:
            return self._vector_store.ingest_text(text, source, thread_id)
        except ValueError as exc:
            raise InvalidInputError(str(exc)) from exc
        except Exception as exc:
            logger.exception("Indexing failed for %r", source)
            raise ExternalServiceError("The document could not be indexed.") from exc

    @staticmethod
    def _validate_thread_id(thread_id: str) -> None:
        if not thread_id or not thread_id.strip():
            raise InvalidInputError("thread_id is required.")
