"""Chroma vector-store adapter.

The collection is still ``website_rag`` with cosine distance and the same
metadata fields (``thread_id``, ``source``, ``chunk_index``), so existing
embeddings remain readable.
"""

from __future__ import annotations

import logging
import threading

from langchain_chroma import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.config import Settings
from app.rag.chunking import split_text
from app.rag.embeddings import RateLimitedEmbeddings

logger = logging.getLogger(__name__)


def build_filter(thread_id: str, source: str | None = None) -> dict:
    """Build the Chroma metadata filter for a thread (and optional source)."""
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id is required.")
    if source:
        return {"$and": [{"thread_id": thread_id}, {"source": source}]}
    return {"thread_id": thread_id}


class ChromaVectorStore:
    """Owns the Chroma collection and the Gemini embedding pipeline."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._store: Chroma | None = None
        self._init_lock = threading.Lock()

    def initialize(self) -> None:
        if self._store is not None:
            return

        with self._init_lock:
            if self._store is not None:
                return

            api_key = self._settings.require_secret("google_api_key")
            path = self._settings.chroma_path
            path.mkdir(parents=True, exist_ok=True)

            base = GoogleGenerativeAIEmbeddings(
                model=self._settings.embedding_model,
                api_key=api_key,
            )
            embeddings = RateLimitedEmbeddings(
                base,
                max_texts_per_minute=(self._settings.embedding_max_texts_per_minute),
                batch_size=self._settings.embedding_batch_size,
                max_retries=self._settings.embedding_max_retries,
            )
            self._store = Chroma(
                collection_name=self._settings.chroma_collection,
                embedding_function=embeddings,
                persist_directory=str(path),
                collection_metadata={"hnsw:space": "cosine"},
            )
            logger.info(
                "Chroma collection %r ready at %s",
                self._settings.chroma_collection,
                path,
            )

    def _require_store(self) -> Chroma:
        if self._store is None:
            self.initialize()
        if self._store is None:  # pragma: no cover - defensive
            raise RuntimeError("Vector store is not initialized.")
        return self._store

    def healthcheck(self) -> bool:
        try:
            self._require_store()._collection.count()
            return True
        except Exception:
            logger.exception("Vector-store healthcheck failed")
            return False

    def ingest_text(self, text: str, source: str, thread_id: str) -> int:
        """Replace the chunks for (thread, source) and store the new ones."""
        if not text or not text.strip():
            raise ValueError("No text to ingest.")
        build_filter(thread_id)

        chunks = split_text(
            text,
            self._settings.chunk_size,
            self._settings.chunk_overlap,
        )
        if not chunks:
            return 0

        store = self._require_store()
        store.delete(where=build_filter(thread_id, source))

        ids = [f"{thread_id}_{source}_chunks_{i}" for i in range(len(chunks))]
        metadatas = [
            {"source": source, "thread_id": thread_id, "chunk_index": i}
            for i in range(len(chunks))
        ]
        store.add_texts(chunks, metadatas=metadatas, ids=ids)
        return len(chunks)

    def retrieve(
        self,
        question: str,
        thread_id: str,
        source: str | None = None,
        top_k: int | None = None,
    ) -> list[str]:
        if not question.strip():
            raise ValueError("Question cannot be empty.")

        metadata_filter = build_filter(thread_id, source)
        k = top_k if top_k is not None else self._settings.retrieval_top_k
        if k <= 0:
            raise ValueError("top_k must be greater than zero.")

        documents = self._require_store().similarity_search(
            question,
            k=k,
            filter=metadata_filter,
        )
        return [document.page_content for document in documents]

    def delete_thread(self, thread_id: str) -> None:
        build_filter(thread_id)
        self._require_store().delete(where={"thread_id": thread_id})
