import json
import logging
import os
import sqlite3
from functools import lru_cache
from typing import Annotated, TypedDict
import  asyncio

from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    HumanMessage,
    ToolMessage,
)
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnableConfig
from langchain_groq import ChatGroq
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph.message import add_messages

import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from agent.job_sreach_Agent import agent
from rags.rag_workflow import retrieve_chunks

logger = logging.getLogger(__name__)

CHECKPOINT_DB = "checkpoints.sqlite"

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

RAG_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a helpful job assistant. Answer the user's question "
            "using only the provided document context and web search "
            "results. If the answer is not in either, say that the "
            "information is not available. When web search results contain "
            "job listings, mention the job title, the link and a short "
            "description for each.",
        ),
        MessagesPlaceholder("history"),
        (
            "human",
            "Document context:\n{context}\n\n"
            "Web search results:\n{search_results}\n\n"
            "Question: {question}",
        ),
    ]
)


class RAGState(TypedDict):
    question: str
    source: str | None
    context: list[str]
    answer: str
    messages: Annotated[list[AnyMessage], add_messages]
    search_results: str
    jobs: list[dict]
    use_web_search: bool | None


@lru_cache(maxsize=1)
def get_llm() -> ChatGroq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError(
            "GROQ_API_KEY .env file mein set nahi hai."
        )

    return ChatGroq(
        model="openai/gpt-oss-120b",
        api_key=api_key,
    )


@lru_cache(maxsize=1)
def get_checkpointer() -> SqliteSaver:
    conn = sqlite3.connect(CHECKPOINT_DB, check_same_thread=False)
    checkpointer = SqliteSaver(conn)
    checkpointer.setup()
    return checkpointer


def retrieve_node(state: RAGState, config: RunnableConfig) -> dict:
    thread_id = (config.get("configurable") or {}).get("thread_id")
    if not thread_id:
        raise ValueError("thread_id is required for retrieval.")

    return {
        "question": state["question"],
        "source": state.get("source"),
        "context": retrieve_chunks(
            state["question"],
            thread_id,
            source=state.get("source"),
        ),
        "answer": "",
        "search_results": "",
        "jobs": [],
        "messages": [HumanMessage(content=state["question"])],
    }


def _is_job_query(question: str) -> bool:
    lowered = question.lower()
    return any(keyword in lowered for keyword in JOB_KEYWORDS)


def route_after_retrieve(state: RAGState) -> str:
    override = state.get("use_web_search")

    if override is True:
        return "web_search_node"
    if override is False:
        return "generate"

    if _is_job_query(state["question"]):
        return "web_search_node"
    if not state.get("context"):
        return "web_search_node"

    return "generate"


def _extract_jobs(messages: list[AnyMessage]) -> list[dict]:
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


def web_search_node(state: RAGState) -> dict:
    context = state.get("context") or []

    try:
        result = agent.invoke(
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

        messages = result.get("messages", [])
        final_message = messages[-1] if messages else None
        search_results = (
            str(final_message.content) if final_message is not None else ""
        )

        return {
            "search_results": search_results,
            "jobs": _extract_jobs(messages),
        }

    except Exception:
        logger.exception("Web job search failed for %r", state["question"])
        return {
            "search_results": (
                "Web job search is currently unavailable."
            ),
            "jobs": [],
        }


def generate_node(state: RAGState) -> dict:
    context = "\n\n".join(state.get("context") or [])
    jobs = state.get("jobs") or []
    search_results = state.get("search_results") or ""

    if jobs:
        listings = "\n".join(
            f"- {job.get('title')} | {job.get('url')} | "
            f"{job.get('description')}"
            for job in jobs
        )
        search_results = (
            f"{search_results}\n\nStructured job listings:\n{listings}"
        ).strip()

    history = state.get("messages", [])[:-1]

    chain = RAG_PROMPT | get_llm() | StrOutputParser()

    answer = chain.invoke(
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


def build_rag_graph():
    from langgraph.graph import END, StateGraph

    workflow = StateGraph(RAGState)

    workflow.add_node("retrieve", retrieve_node)
    workflow.add_node("generate", generate_node)
    workflow.add_node("web_search_node", web_search_node)

    workflow.set_entry_point("retrieve")
    workflow.add_conditional_edges("retrieve", route_after_retrieve,
        {
            "web_search_node": "web_search_node",
            "generate": "generate",
        },
    )
    workflow.add_edge("web_search_node", "generate")
    workflow.add_edge("generate", END)

    return workflow.compile(checkpointer=get_checkpointer())


rag_graph = build_rag_graph()


async def query_rag(
    question: str,
    thread_id: str,
    source: str | None = None,
    use_web_search: bool | None = None,
) -> dict:
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id is required.")


    inputs = {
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

    print("\n--- Assistant Response ---")
    
    # 2. astream_events loop lagaya live tokens CLI par print karne ke liye
    async for event in rag_graph.astream_events(inputs, config=config, version="v2"):
        # Jab LLM naya token generate karega, to yeh event fire hoga
        if event["event"] == "on_chat_model_stream":
            chunk = event["data"].get("chunk")
            if chunk and chunk.content:
                # flush=True se token foran CLI par bager rkay print hoga
                print(chunk.content, end="", flush=True)

        # 3. Stream khatam honay ke baad final state uthayein takay dict return ho sakay
    snapshot = await rag_graph.aget_state(config)
    result = snapshot.values or {}

    

    return {
        "question": result["question"],
        "source": result.get("source"),
        "thread_id": thread_id,
        "answer": result["answer"],
        "context": result.get("context") or [],
        "jobs": result.get("jobs") or [],
    }


def get_thread_messages(thread_id: str) -> list[dict]:
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id is required.")

    snapshot = rag_graph.get_state({"configurable": {"thread_id": thread_id}})
    values = getattr(snapshot, "values", None) or {}

    messages = []
    for message in values.get("messages", []):
        if isinstance(message, HumanMessage):
            messages.append(
                {"role": "user", "content": message.content, "context": []}
            )
        elif isinstance(message, AIMessage):
            messages.append(
                {
                    "role": "assistant",
                    "content": message.content,
                    "context": list(
                        message.additional_kwargs.get("context") or []
                    ),
                    "jobs": list(
                        message.additional_kwargs.get("jobs") or []
                    ),
                }
            )

    return messages


def delete_thread_state(thread_id: str) -> None:
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id is required.")

    get_checkpointer().delete_thread(thread_id)



if __name__ == "__main__":
    # Apni CLI block mein async function ko chalane ke liye asyncio.run() use karein
    async def main():
        response = await query_rag(
            question="What is LangGraph?", 
            thread_id="test_thread_1"
        )
        print("Final Returned Dictionary:", response)

    asyncio.run(main())