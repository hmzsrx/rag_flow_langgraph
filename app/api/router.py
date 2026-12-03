"""Router aggregation.

The API is mounted twice: canonically under ``/api/v1`` and once without a
prefix for backwards compatibility (hidden from the OpenAPI schema).
"""

from fastapi import APIRouter

from app.api.routes import documents, health, queries, threads

health_router = APIRouter()
health_router.include_router(health.router)

api_router = APIRouter()
api_router.include_router(threads.router)
api_router.include_router(documents.router)
api_router.include_router(queries.router)
