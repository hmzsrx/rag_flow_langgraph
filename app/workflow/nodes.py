"""Node factories for the workflow.

Each factory receives its dependencies, which keeps the graph free of
module-level clients and makes it testable with fakes.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableConfig

from app.rag.vector_store import ChromaVectorStore
from app.workflow.prompts import RAG_PROMPT
from app.workflow.state import RAGState

logger = logging.getLogger(__name__)


def extract_jobs(messages: list[AnyMessage]) -> list[dict]:
    """Read structured listings from the most recent ``search_jobs`` result."""
    for message in reversed(messages):
        if not isinstance(message, ToolMessage):
            continue
        if message.name != "search_jobs":
            continue

        content = message.content

        if isinstance(content, str):
            try:
                data = json.loads(content)
            except json.JSONDecodeError:
                return []
        elif isinstance(content, list):
            data = content
        else:
            return []

        if not isinstance(data, list):
            return []

        return [
            item
            for item in data
            if isinstance(item, dict)
            and ("title" in item or "url" in item)
            and "error" not in item
            and "message" not in item
        ]

    return []


def make_retrieve_node(vector_store: ChromaVectorStore):
    async def retrieve_node(state: RAGState, config: RunnableConfig) -> dict:
        thread_id = (config.get("configurable") or {}).get("thread_id")
        if not thread_id:
            raise ValueError("thread_id is required for retrieval.")

        context = await asyncio.to_thread(
            vector_store.retrieve,
            state["question"],
            thread_id,
            state.get("source"),
        )

        return {
            "question": state["question"],
            "source": state.get("source"),
            "context": context,
            "answer": "",
            "search_results": "",
            "jobs": [],
            "messages": [HumanMessage(content=state["question"])],
        }

    return retrieve_node


def make_web_search_node(search_agent: Any):
    async def web_search_node(state: RAGState) -> dict:
        context = state.get("context") or []

        try:
            result = await search_agent.ainvoke(
                {
                    "messages": [
                        {
                            "role": "user",
                            "content": (
                                f"Question: {state['question']}\n"
                                f"Retrieved context: {context}\n"
                                "Search the web for job openings relevant to "
                                "this question."
                            ),
                        }
                    ]
                }
            )
        except Exception:
            logger.exception(
                "Web job search failed for %r",
                state["question"],
            )
            return {
                "search_results": "Web job search is currently unavailable.",
                "jobs": [],
            }

        messages = result.get("messages", [])
        final_message = messages[-1] if messages else None
        search_results = str(final_message.content) if final_message is not None else ""

        return {
            "search_results": search_results,
            "jobs": extract_jobs(messages),
        }

    return web_search_node


def make_generate_node(llm: BaseChatModel):
    async def generate_node(state: RAGState) -> dict:
        context = "\n\n".join(state.get("context") or [])
        jobs = state.get("jobs") or []
        search_results = state.get("search_results") or ""

        if jobs:
            listings = "\n".join(
                f"- {job.get('title')} | {job.get('url')} | {job.get('description')}"
                for job in jobs
            )
            search_results = (
                f"{search_results}\n\nStructured job listings:\n{listings}"
            ).strip()

        history = state.get("messages", [])[:-1]

        chain = RAG_PROMPT | llm | StrOutputParser()
        answer = await chain.ainvoke(
            {
                "context": context or "No relevant document context found.",
                "search_results": search_results or "No web search results.",
                "question": state["question"],
                "history": history,
            }
        )

        return {
            "question": state["question"],
            "source": state.get("source"),
            "context": state.get("context") or [],
            "answer": answer,
            "jobs": jobs,
            "messages": [
                AIMessage(
                    content=answer,
                    additional_kwargs={
                        "context": state.get("context") or [],
                        "jobs": jobs,
                    },
                )
            ],
        }

    return generate_node
