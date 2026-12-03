"""Shared state for the RAG/job-search graph."""

from __future__ import annotations

from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class RAGState(TypedDict):
    question: str
    source: str | None
    context: list[str]
    answer: str
    messages: Annotated[list[AnyMessage], add_messages]
    search_results: str
    jobs: list[dict]
    use_web_search: bool | None
