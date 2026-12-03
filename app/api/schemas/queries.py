"""Query API schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.api.schemas.common import JobListingSchema


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    thread_id: str = Field(..., min_length=1, max_length=100)
    source: str | None = Field(None, max_length=300)
    use_web_search: bool | None = Field(
        None,
        description=(
            "Force or disable web job search. Leave empty to decide "
            "automatically based on the question."
        ),
    )


class QueryResponse(BaseModel):
    question: str
    source: str | None
    thread_id: str
    answer: str
    context: list[str]
    jobs: list[JobListingSchema] = Field(default_factory=list)
