"""Question-answering endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import ContainerDep, require_auth
from app.api.schemas.common import JobListingSchema
from app.api.schemas.queries import QueryRequest, QueryResponse

router = APIRouter(
    tags=["queries"],
    dependencies=[Depends(require_auth)],
)


@router.post(
    "/query-rag",
    response_model=QueryResponse,
    summary="Answer a question from documents and/or live job search",
)
async def query_rag(
    request: QueryRequest,
    container: ContainerDep,
) -> QueryResponse:
    result = await container.queries.ask(
        question=request.question,
        thread_id=request.thread_id,
        source=request.source,
        use_web_search=request.use_web_search,
    )

    return QueryResponse(
        question=result.question,
        source=result.source,
        thread_id=result.thread_id,
        answer=result.answer,
        context=result.context,
        jobs=[JobListingSchema(**job.to_dict()) for job in result.jobs],
    )
