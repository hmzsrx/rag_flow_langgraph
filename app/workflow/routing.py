"""Routing rules for the workflow."""

from __future__ import annotations

from app.workflow.state import RAGState

JOB_KEYWORDS = (
    "job",
    "jobs",
    "vacancy",
    "vacancies",
    "hiring",
    "opening",
    "openings",
    "career",
    "careers",
    "position",
    "positions",
    "role",
    "roles",
    "internship",
    "remote",
    "salary",
    "naukri",
    "mlazmat",
)


def is_job_query(question: str) -> bool:
    lowered = question.lower()
    return any(keyword in lowered for keyword in JOB_KEYWORDS)


def route_after_retrieve(state: RAGState) -> str:
    override = state.get("use_web_search")

    if override is True:
        return "web_search_node"
    if override is False:
        return "generate"

    if is_job_query(state["question"]):
        return "web_search_node"
    if not state.get("context"):
        return "web_search_node"

    return "generate"
