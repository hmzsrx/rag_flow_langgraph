import os
import sqlite3
from functools import lru_cache
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import RunnableConfig
from langchain_groq import ChatGroq
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph.message import add_messages

from rags.rag_workflow import retrieve_chunks


CHECKPOINT_DB = "checkpoints.sqlite"

RAG_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a helpful assistant. Answer the user's question "
            "using only the provided context. If the answer is not in "
            "the context, say that the information is not available.",
        ),
        MessagesPlaceholder("history"),
        (
            "human",
            "Context:\n{context}\n\nQuestion: {question}",
        ),
    ]
)


class RAGState(TypedDict):
    question: str
    source: str | None
    context: list[str]
    answer: str
    messages: Annotated[list[AnyMessage], add_messages]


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
        "messages": [HumanMessage(content=state["question"])],
    }


def generate_node(state: RAGState) -> dict:
    context = "\n\n".join(state["context"])
    history = state.get("messages", [])[:-1]

    chain = RAG_PROMPT | get_llm() | StrOutputParser()

    answer = chain.invoke(
        {
            "context": context or "No relevant context found.",
            "question": state["question"],
            "history": history,
        }
    )

    return {
        "question": state["question"],
        "source": state.get("source"),
        "context": state["context"],
        "answer": answer,
        "messages": [
            AIMessage(
                content=answer,
                additional_kwargs={"context": state["context"]},
            )
        ],
    }


def build_rag_graph():
    from langgraph.graph import END, StateGraph

    workflow = StateGraph(RAGState)

    workflow.add_node("retrieve", retrieve_node)
    workflow.add_node("generate", generate_node)

    workflow.set_entry_point("retrieve")
    workflow.add_edge("retrieve", "generate")
    workflow.add_edge("generate", END)

    return workflow.compile(checkpointer=get_checkpointer())


rag_graph = build_rag_graph()


def query_rag(
    question: str,
    thread_id: str,
    source: str | None = None,
) -> dict:
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id is required.")

    result = rag_graph.invoke(
        {
            "question": question,
            "source": source,
            "context": [],
            "answer": "",
            "messages": [],
        },
        config={"configurable": {"thread_id": thread_id}},
    )

    return {
        "question": result["question"],
        "source": result.get("source"),
        "thread_id": thread_id,
        "answer": result["answer"],
        "context": result["context"],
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
                    "context": list(message.additional_kwargs.get("context") or []),
                }
            )

    return messages


def delete_thread_state(thread_id: str) -> None:
    if not thread_id or not thread_id.strip():
        raise ValueError("thread_id is required.")

    get_checkpointer().delete_thread(thread_id)
