"""FastAPI application factory and lifecycle."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.errors import register_exception_handlers
from app.api.middleware import RequestContextMiddleware
from app.api.router import api_router, health_router
from app.config import Settings, get_settings
from app.container import AppContainer, build_container
from app.logging_config import configure_logging


def create_app(
    settings: Settings | None = None,
    container: AppContainer | None = None,
) -> FastAPI:
    """Build the ASGI app.

    ``container`` is injected by tests; in production it is built inside the
    lifespan so importing the module performs no I/O.
    """
    settings = settings or get_settings()
    configure_logging(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        nonlocal container
        owns_container = container is None
        if container is None:
            container = build_container(settings)
        app.state.container = container
        try:
            yield
        finally:
            if owns_container:
                container.close()

    app = FastAPI(
        title=settings.app_name,
        description=(
            "RAG assistant over your PDFs and webpages, with live job search."
        ),
        version=settings.app_version,
        lifespan=lifespan,
    )

    app.add_middleware(RequestContextMiddleware)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=False,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(api_router, prefix="/api/v1")
    # Backwards-compatible aliases for the original unprefixed paths.
    app.include_router(api_router, include_in_schema=False)

    return app


app = create_app()
