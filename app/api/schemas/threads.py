"""Thread API schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.api.schemas.common import JobListingSchema


class CreateThreadResponse(BaseModel):
    thread_id: str


class ThreadInfo(BaseModel):
    thread_id: str
    title: str
    created_at: str
    updated_at: str


class ThreadMessage(BaseModel):
    role: str
    content: str
    context: list[str] = Field(default_factory=list)
    jobs: list[JobListingSchema] = Field(default_factory=list)


class ThreadMessagesResponse(BaseModel):
    thread_id: str
    messages: list[ThreadMessage]


class DeleteThreadResponse(BaseModel):
    thread_id: str
    message: str
