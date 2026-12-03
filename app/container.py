"""Composition root: builds adapters, workflow and services once per app."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial

from app.agents.job_search import build_job_search_agent
from app.agents.tools import make_search_jobs_tool
from app.config import Settings
from app.infrastructure.checkpointer import (
    CheckpointerHandle,
    create_checkpointer,
)
from app.infrastructure.exa_client import ExaJobSearcher
from app.infrastructure.extractors.pdf import extract_text_from_pdf
from app.infrastructure.extractors.web import extract_text_from_url
from app.infrastructure.llm import build_chat_model
from app.infrastructure.thread_repository import ThreadRepository
from app.rag.vector_store import ChromaVectorStore
from app.services.ingestion import IngestionService
from app.services.queries import QueryService
from app.services.threads import ThreadService
from app.workflow.graph import RagWorkflow, build_graph

REQUIRED_HEALTH_CHECKS = (
    "thread_db",
    "checkpointer",
    "vector_store",
    "groq_api_key",
    "google_api_key",
)


@dataclass(slots=True)
class AppContainer:
    settings: Settings
    repository: ThreadRepository
    vector_store: ChromaVectorStore
    checkpointer: CheckpointerHandle
    workflow: RagWorkflow
    threads: ThreadService
    ingestion: IngestionService
    queries: QueryService

    def readiness(self) -> dict:
        checks = {
            "thread_db": self.repository.healthcheck(),
            "checkpointer": self.checkpointer.healthcheck(),
            "vector_store": self.vector_store.healthcheck(),
            "groq_api_key": self.settings.groq_api_key is not None,
            "google_api_key": self.settings.google_api_key is not None,
            "exa_api_key": self.settings.exa_api_key is not None,
        }
        ready = all(checks[name] for name in REQUIRED_HEALTH_CHECKS)
        return {
            "status": "ok" if ready else "degraded",
            "checks": checks,
        }

    def close(self) -> None:
        self.checkpointer.close()


def build_container(settings: Settings) -> AppContainer:
    settings.resolved_data_dir.mkdir(parents=True, exist_ok=True)

    repository = ThreadRepository(settings.thread_db)
    repository.initialize()

    vector_store = ChromaVectorStore(settings)
    vector_store.initialize()

    checkpointer = create_checkpointer(settings.checkpoint_db)

    model = build_chat_model(settings)
    searcher = ExaJobSearcher(settings)
    search_tool = make_search_jobs_tool(searcher)
    search_agent = build_job_search_agent(model, search_tool)

    graph = build_graph(vector_store, search_agent, model, checkpointer.saver)
    workflow = RagWorkflow(graph, settings)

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
        pdf_extractor=extract_text_from_pdf,
        url_extractor=partial(extract_text_from_url, settings=settings),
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
