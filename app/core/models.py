"""Domain models shared by services, workflow and infrastructure.

These are intentionally plain dataclasses: they carry data between layers
without coupling the domain to FastAPI, LangChain or Pydantic.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class JobListing:
    title: str | None = None
    url: str | None = None
    description: str | None = None
    published_date: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {
            "title": self.title,
            "url": self.url,
            "description": self.description,
            "published_date": self.published_date,
        }

    @classmethod
    def from_dict(cls, data: dict) -> JobListing:
        return cls(
            title=data.get("title"),
            url=data.get("url"),
            description=data.get("description"),
            published_date=data.get("published_date"),
        )


@dataclass(slots=True)
class ThreadRecord:
    thread_id: str
    title: str
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, str]:
        return {
            "thread_id": self.thread_id,
            "title": self.title,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(slots=True)
class IngestionResult:
    source: str
    thread_id: str
    characters_extracted: int
    chunks_stored: int
    text_preview: str
    message: str


@dataclass(slots=True)
class QueryResult:
    question: str
    thread_id: str
    answer: str
    context: list[str] = field(default_factory=list)
    jobs: list[JobListing] = field(default_factory=list)
    source: str | None = None
