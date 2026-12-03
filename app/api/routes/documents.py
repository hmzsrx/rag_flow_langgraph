"""Document ingestion endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile
from starlette.concurrency import run_in_threadpool

from app.api.deps import ContainerDep, require_auth
from app.api.schemas.documents import (
    PdfUploadResponse,
    UrlProcessResponse,
    URLRequest,
)

router = APIRouter(
    tags=["documents"],
    dependencies=[Depends(require_auth)],
)


@router.post(
    "/upload-pdf",
    response_model=PdfUploadResponse,
    summary="Extract, chunk and index a PDF into a thread",
)
async def upload_pdf(
    file: Annotated[UploadFile, File()],
    thread_id: Annotated[str, Form()],
    container: ContainerDep,
) -> PdfUploadResponse:
    filename = file.filename or ""
    content = await file.read(container.settings.max_pdf_bytes + 1)

    result = await run_in_threadpool(
        container.ingestion.ingest_pdf,
        thread_id,
        filename,
        content,
    )

    return PdfUploadResponse(
        filename=filename,
        source=result.source,
        thread_id=result.thread_id,
        characters_extracted=result.characters_extracted,
        chunks_stored=result.chunks_stored,
        text_preview=result.text_preview,
        message=result.message,
    )


@router.post(
    "/scrape-url",
    response_model=UrlProcessResponse,
    summary="Download, extract and index a webpage into a thread",
)
async def scrape_url(
    request: URLRequest,
    container: ContainerDep,
) -> UrlProcessResponse:
    url = str(request.url)
    result = await run_in_threadpool(
        container.ingestion.ingest_url,
        request.thread_id,
        url,
    )

    return UrlProcessResponse(
        url=url,
        thread_id=result.thread_id,
        characters_extracted=result.characters_extracted,
        chunks_stored=result.chunks_stored,
        text_preview=result.text_preview,
        message=result.message,
    )
