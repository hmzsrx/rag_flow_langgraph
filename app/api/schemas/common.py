"""Models shared by several API schemas."""

from __future__ import annotations

from pydantic import BaseModel


class JobListingSchema(BaseModel):
    title: str | None = None
    url: str | None = None
    description: str | None = None
    published_date: str | None = None


class ErrorResponse(BaseModel):
    detail: str
    code: str
    request_id: str | None = None
