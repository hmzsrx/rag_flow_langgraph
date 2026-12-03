"""LangChain agent that extracts a role/location and calls ``search_jobs``."""

from __future__ import annotations

from typing import Any

from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool

JOB_SEARCH_SYSTEM_PROMPT = (
    "You are a job search assistant. From the user's question, extract the "
    "job title and location. Then call the `search_jobs` tool to find current "
    "openings. Use location 'Pakistan' when the user does not specify one. "
    "Only use the tool results in your reply and never invent listings. "
    "If the tool returns an error, say that job search is unavailable."
)


def build_job_search_agent(model: BaseChatModel, tool: BaseTool) -> Any:
    """Create the compiled LangChain agent for live job search."""
    return create_agent(
        model=model,
        tools=[tool],
        system_prompt=JOB_SEARCH_SYSTEM_PROMPT,
    )
