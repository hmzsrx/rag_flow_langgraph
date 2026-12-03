"""Shared fixtures: a fully in-memory container and TestClient apps."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import InMemorySaver

from app.config import Settings
from app.container import AppContainer
from app.core.models import JobListing, QueryResult
from app.infrastructure.thread_repository import ThreadRepository
from app.main import create_app
from app.services.ingestion import IngestionService
from app.services.queries import QueryService
from app.services.threads import ThreadService
from app.workflow.graph import RagWorkflow, build_graph


class FakeVectorStore:
    def __init__(self) -> None:
        self.ingested: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.retrieve_result: list[str] = ["document chunk"]

    def ingest_text(self, text: str, source: str, thread_id: str) -> int:
        self.ingested.append((text, source, thread_id))
        return 2

    def retrieve(
        self,
        question: str,
        thread_id: str,
        source: str | None = None,
        top_k: int | None = None,
    ) -> list[str]:
        return list(self.retrieve_result)

    def delete_thread(self, thread_id: str) -> None:
        self.deleted.append(thread_id)

    def healthcheck(self) -> bool:
        return True


class FakeCheckpointer:
    def __init__(self) -> None:
        self.deleted: list[str] = []

    def delete_thread(self, thread_id: str) -> None:
        self.deleted.append(thread_id)

    def healthcheck(self) -> bool:
        return True

    def close(self) -> None:
        pass


class FakeWorkflow:
    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.fail_with: Exception | None = None

    async def answer(
        self,
        question: str,
        thread_id: str,
        source: str | None = None,
        use_web_search: bool | None = None,
    ) -> QueryResult:
        self.calls.append(
            {
                "question": question,
                "thread_id": thread_id,
                "source": source,
                "use_web_search": use_web_search,
            }
        )
        if self.fail_with is not None:
            raise self.fail_with
        return QueryResult(
            question=question,
            thread_id=thread_id,
            answer="Test answer.",
            context=["document chunk"],
            jobs=[
                JobListing(
                    title="AI Engineer",
                    url="https://example.com/job",
                    description="Build things.",
                )
            ],
            source=source,
        )

    async def messages(self, thread_id: str) -> list[dict]:
        return [
            {"role": "user", "content": "hello", "context": [], "jobs": []},
            {
                "role": "assistant",
                "content": "Test answer.",
                "context": ["document chunk"],
                "jobs": [],
            },
        ]


class StaticChatModel(BaseChatModel):
    @property
    def _llm_type(self) -> str:
        return "static-test-model"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        return ChatResult(
            generations=[ChatGeneration(message=AIMessage(content="Final answer."))]
        )


class StaticSearchAgent:
    def __init__(self) -> None:
        self.calls = 0

    async def ainvoke(self, payload, config=None):
        self.calls += 1
        jobs = [
            {
                "title": "AI Engineer",
                "url": "https://example.com/job",
                "description": "Build things.",
                "published_date": None,
            }
        ]
        return {
            "messages": [
                ToolMessage(
                    content=json.dumps(jobs),
                    name="search_jobs",
                    tool_call_id="call-1",
                ),
                AIMessage(content="Found one job."),
            ]
        }


def build_settings(tmp_path: Path, **overrides) -> Settings:
    values = {
        "_env_file": None,
        "environment": "test",
        "log_level": "WARNING",
        "stream_console": False,
        "data_dir": tmp_path,
        "thread_db_path": tmp_path / "state.sqlite",
        "checkpoint_db_path": tmp_path / "checkpoints.sqlite",
        "groq_api_key": "test-groq-key",
        "google_api_key": "test-google-key",
        "exa_api_key": None,
        "max_pdf_bytes": 1024,
    }
    values.update(overrides)
    return Settings(**values)


def build_test_container(settings: Settings) -> AppContainer:
    repository = ThreadRepository(settings.thread_db)
    repository.initialize()

    vector_store = FakeVectorStore()
    checkpointer = FakeCheckpointer()
    workflow = FakeWorkflow()

    threads = ThreadService(
        repository=repository,
        vector_store=vector_store,
        checkpointer=checkpointer,
        workflow=workflow,
    )
    ingestion = IngestionService(
        settings=settings,
        repository=repository,
        vector_store=vector_store,
        pdf_extractor=lambda content: "Extracted resume text",
        url_extractor=lambda url: "Extracted webpage text",
    )
    queries = QueryService(repository=repository, workflow=workflow)

    return AppContainer(
        settings=settings,
        repository=repository,
        vector_store=vector_store,
        checkpointer=checkpointer,
        workflow=workflow,
        threads=threads,
        ingestion=ingestion,
        queries=queries,
    )


def make_client(container: AppContainer) -> TestClient:
    app = create_app(settings=container.settings, container=container)
    return TestClient(app)


@pytest.fixture
def container(tmp_path: Path) -> AppContainer:
    return build_test_container(build_settings(tmp_path))


@pytest.fixture
def client(container: AppContainer):
    with make_client(container) as test_client:
        yield test_client


@pytest.fixture
def auth_client(tmp_path: Path):
    settings = build_settings(tmp_path, api_token="secret-token")
    with make_client(build_test_container(settings)) as test_client:
        yield test_client


@pytest.fixture
def workflow_env(tmp_path: Path):
    settings = build_settings(tmp_path)
    vector_store = FakeVectorStore()
    agent = StaticSearchAgent()
    graph = build_graph(
        vector_store,
        agent,
        StaticChatModel(),
        InMemorySaver(),
    )
    return SimpleNamespace(
        settings=settings,
        vector_store=vector_store,
        agent=agent,
        workflow=RagWorkflow(graph, settings),
    )
