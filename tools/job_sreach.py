import json
import os

from dotenv import load_dotenv
from exa_py import Exa
from langchain_core.tools import tool

load_dotenv()


def get_exa_client() -> Exa:
    api_key = os.getenv("EXA_API_KEY")

    if not api_key:
        raise ValueError("EXA_API_KEY .env mein set nahi hai.")

    return Exa(api_key=api_key)


def _to_json(items: list[dict]) -> str:
    return json.dumps(items, ensure_ascii=False)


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

    query = (
        f"Current job openings for {job_title} "
        f"in {location}. Find job listings with "
        "company name, job description and application link. "
        "Prefer official company career pages and direct job postings."
    )

    try:
        exa = get_exa_client()

        response = exa.search(
            query,
            type="auto",
            num_results=num_results,
            contents={"highlights": True},
        )

        jobs = []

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
                    "published_date": getattr(
                        item, "published_date", None
                    ),
                }
            )

        return _to_json(jobs or [{"message": "No relevant listings found."}])

    except Exception:
        return _to_json([
            {
                "error": (
                    "Job search failed. Check your API key, "
                    "internet connection and Exa API availability."
                )
            }
        ])
