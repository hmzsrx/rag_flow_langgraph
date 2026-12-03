"""Document-ingestion API schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field, HttpUrl


class URLRequest(BaseModel):
    url: HttpUrl = Field(
        ...,
        description="The URL of the document to be processed.",
    )
    thread_id: str = Field(..., min_length=1, max_length=100)


class PdfUploadResponse(BaseModel):
    filename: str
    source: str
    thread_id: str
    characters_extracted: int
    chunks_stored: int
    text_preview: str
    message: str


class UrlProcessResponse(BaseModel):
    url: str
    thread_id: str
    characters_extracted: int
    chunks_stored: int
    text_preview: str
    message: str
