"""Embedding wrapper that respects a per-minute request quota.

Google's free tier counts every text as one request. Texts are sent in
batches and the wrapper waits until the sliding one-minute window has free
capacity before each call. Rate-limit errors are retried using the delay
suggested by the API.
"""

from __future__ import annotations

import re
import threading
import time
from collections import deque

from langchain_core.embeddings import Embeddings


def _is_rate_limit_error(exc: Exception) -> bool:
    text = str(exc).lower()
    return "resource_exhausted" in text or "429" in text or "quota" in text


def _retry_delay(exc: Exception, default: float) -> float:
    text = str(exc)
    for pattern in (
        r"retry in ([0-9.]+)s",
        r'"retryDelay":\s*"([0-9.]+)s"',
    ):
        match = re.search(pattern, text)
        if match:
            return float(match.group(1)) + 1.0
    return default


class RateLimitedEmbeddings(Embeddings):
    """Wrap an embeddings model with a sliding-window request limiter."""

    def __init__(
        self,
        base: Embeddings,
        max_texts_per_minute: int = 90,
        batch_size: int = 90,
        max_retries: int = 6,
    ) -> None:
        if max_texts_per_minute <= 0:
            raise ValueError("max_texts_per_minute must be greater than zero.")
        if batch_size <= 0:
            raise ValueError("batch_size must be greater than zero.")

        self._base = base
        self._limit = max_texts_per_minute
        self._batch_size = min(batch_size, max_texts_per_minute)
        self._max_retries = max_retries
        self._lock = threading.Lock()
        self._sent: deque[float] = deque()

    def _acquire(self, count: int) -> None:
        while True:
            with self._lock:
                now = time.monotonic()
                while self._sent and now - self._sent[0] >= 60.0:
                    self._sent.popleft()

                if len(self._sent) + count <= self._limit:
                    self._sent.extend([now] * count)
                    return

                wait = 60.0 - (now - self._sent[0]) + 0.5

            time.sleep(max(wait, 0.5))

    def _run(self, func, count: int):
        delay = 60.0
        for attempt in range(self._max_retries + 1):
            self._acquire(count)
            try:
                return func()
            except Exception as exc:
                if attempt == self._max_retries or not _is_rate_limit_error(exc):
                    raise
                time.sleep(_retry_delay(exc, delay))
                delay *= 2

        raise RuntimeError("unreachable")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []

        for start in range(0, len(texts), self._batch_size):
            batch = texts[start : start + self._batch_size]
            vectors.extend(
                self._run(
                    lambda batch=batch: self._base.embed_documents(batch),
                    len(batch),
                )
            )

        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self._run(lambda: self._base.embed_query(text), 1)
