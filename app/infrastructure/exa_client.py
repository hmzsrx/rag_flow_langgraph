"""Exa-backed live job search."""

from __future__ import annotations

import logging

from exa_py import Exa

from app.config import Settings
from app.core.exceptions import ConfigurationError

logger = logging.getLogger(__name__)


class ExaJobSearcher:
    """Creates Exa clients lazily so the app can start without an Exa key."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client: Exa | None = None

    def _get_client(self) -> Exa:
        if self._client is None:
            api_key = self._settings.optional_secret("exa_api_key")
            if not api_key:
                raise ConfigurationError(
                    "EXA_API_KEY is not configured. Add it to your "
                    "environment or .env file."
                )
            self._client = Exa(api_key=api_key)
        return self._client

    def search(
        self,
        job_title: str,
        location: str = "Pakistan",
        num_results: int = 5,
    ) -> list[dict]:
        query = (
            f"Current job openings for {job_title} "
            f"in {location}. Find job listings with "
            "company name, job description and application link. "
            "Prefer official company career pages and direct job postings."
        )
        response = self._get_client().search(
            query,
            type="auto",
            num_results=num_results,
            contents={"highlights": True},
        )

        jobs: list[dict] = []
        for item in response.results:
            highlights = getattr(item, "highlights", None)
            jobs.append(
                {
                    "title": item.title,
                    "url": item.url,
                    "description": (
                        " ".join(highlights)
                        if highlights
                        else "Open the listing for details."
                    ),
                    "published_date": getattr(item, "published_date", None),
                }
            )
        return jobs
