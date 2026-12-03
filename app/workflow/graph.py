"""Graph assembly and the async workflow facade."""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, StateGraph

from app.config import Settings
from app.core.models import JobListing, QueryResult
from app.rag.vector_store import ChromaVectorStore
from app.workflow.nodes import (
    make_generate_node,
    make_retrieve_node,
    make_web_search_node,
)
from app.workflow.routing import route_after_retrieve
from app.workflow.state import RAGState

logger = logging.getLogger(__name__)


def build_graph(
    vector_store: ChromaVectorStore,
    search_agent: Any,
    llm: BaseChatModel,
    checkpointer: BaseCheckpointSaver | None = None,
) -> Any:
    """Compile the retrieve -> (search) -> generate graph."""
    workflow = StateGraph(RAGState)

    workflow.add_node("retrieve", make_retrieve_node(vector_store))
    workflow.add_node("generate", make_generate_node(llm))
    workflow.add_node("web_search_node", make_web_search_node(search_agent))

    workflow.set_entry_point("retrieve")
    workflow.add_conditional_edges(
        "retrieve",
        route_after_retrieve,
        {
            "web_search_node": "web_search_node",
            "generate": "generate",
        },
    )
    workflow.add_edge("web_search_node", "generate")
    workflow.add_edge("generate", END)

    return workflow.compile(checkpointer=checkpointer)


class RagWorkflow:
    """Async facade around the compiled graph."""

    def __init__(self, graph: Any, settings: Settings) -> None:
        self._graph = graph
        self._settings = settings

    async def answer(
        self,
        question: str,
        thread_id: str,
        source: str | None = None,
        use_web_search: bool | None = None,
    ) -> QueryResult:
        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")
        if not thread_id or not thread_id.strip():
            raise ValueError("thread_id is required.")

        inputs: dict[str, Any] = {
            "question": question,
            "source": source,
            "context": [],
            "answer": "",
            "messages": [],
            "search_results": "",
            "jobs": [],
            "use_web_search": use_web_search,
        }
        config = {"configurable": {"thread_id": thread_id}}

        if self._settings.stream_console:
            async for event in self._graph.astream_events(
                inputs,
                config=config,
                version="v2",
            ):
                if event["event"] == "on_chat_model_stream":
                    chunk = event["data"].get("chunk")
                    content = getattr(chunk, "content", None)
                    if isinstance(content, str) and content:
                        print(content, end="", flush=True)

            snapshot = await self._graph.aget_state(config)
            values = snapshot.values or {}
        else:
            values = await self._graph.ainvoke(inputs, config=config)

        jobs = [
            JobListing.from_dict(item)
            for item in values.get("jobs") or []
            if isinstance(item, dict)
        ]

        return QueryResult(
            question=values.get("question", question),
            thread_id=thread_id,
            answer=values.get("answer", ""),
            context=list(values.get("context") or []),
            jobs=jobs,
            source=values.get("source"),
        )

    async def messages(self, thread_id: str) -> list[dict]:
        if not thread_id or not thread_id.strip():
            raise ValueError("thread_id is required.")

        snapshot = await self._graph.aget_state(
            {"configurable": {"thread_id": thread_id}}
        )
        values = getattr(snapshot, "values", None) or {}

        messages: list[dict] = []
        for message in values.get("messages", []):
            if isinstance(message, HumanMessage):
                messages.append(
                    {
                        "role": "user",
                        "content": message.content,
                        "context": [],
                        "jobs": [],
                    }
                )
            elif isinstance(message, AIMessage):
                messages.append(
                    {
                        "role": "assistant",
                        "content": message.content,
                        "context": list(message.additional_kwargs.get("context") or []),
                        "jobs": list(message.additional_kwargs.get("jobs") or []),
                    }
                )

        return messages
