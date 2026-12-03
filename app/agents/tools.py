"""LangChain tools used by the job-search agent."""

from __future__ import annotations

import json
import logging
from typing import Protocol

from langchain_core.tools import BaseTool, tool

logger = logging.getLogger(__name__)


class JobSearcher(Protocol):
    def search(
        self,
        job_title: str,
        location: str,
        num_results: int,
    ) -> list[dict]: ...


def _to_json(items: list[dict]) -> str:
    return json.dumps(items, ensure_ascii=False)


def make_search_jobs_tool(searcher: JobSearcher) -> BaseTool:
    """Build the ``search_jobs`` tool around an injected search backend."""

    @tool
    def search_jobs(
        job_title: str,
        location: str = "Pakistan",
        num_results: int = 5,
    ) -> str:
        """Search the web for job openings by job title and location.

        Args:
            job_title: Job role, e.g. AI Engineer or Python Developer.
            location: Target country or city, e.g. Pakistan or Remote.
            num_results: Number of search results, from 1 to 10.
        """
        if not job_title.strip():
            return _to_json([{"error": "Job title cannot be empty."}])

        num_results = max(1, min(num_results, 10))

        try:
            jobs = searcher.search(job_title, location, num_results)
        except Exception:
            logger.exception(
                "Job search failed for %r in %r",
                job_title,
                location,
            )
            return _to_json(
                [
                    {
                        "error": (
                            "Job search failed. Check your API key, "
                            "internet connection and Exa API availability."
                        )
                    }
                ]
            )

        return _to_json(jobs or [{"message": "No relevant listings found."}])

    return search_jobs
