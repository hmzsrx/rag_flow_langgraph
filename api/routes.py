import logging
from pathlib import Path
from tempfile import NamedTemporaryFile

import pymupdf
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from api.schema import (
    CreateThreadResponse,
    DeleteThreadResponse,
    PdfUploadResponse,
    QueryRequest,
    QueryResponse,
    ThreadInfo,
    ThreadMessagesResponse,
    URLRequest,
    UrlProcessResponse,
)
from app import thread_store
from app.pdf_loder import extract_text_from_pdf
from app.web_scrap import extract_text_from_url
from graph.rag_graph import (
    delete_thread_state,
    get_thread_messages,
    query_rag,
)
from rags.rag_workflow import delete_thread_chunks, ingest_text


router = APIRouter()
logger = logging.getLogger(__name__)
if not logger.handlers:
    _file_handler = logging.FileHandler("backend_errors.log", encoding="utf-8")
    _file_handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    logger.addHandler(_file_handler)
    logger.setLevel(logging.INFO)

MAX_PDF_SIZE = 10 * 1024 * 1024  # 10 MB
THREAD_LIMIT = 50


@router.post("/threads", response_model=CreateThreadResponse)
def create_new_thread():
    thread = thread_store.create_thread()
    return {"thread_id": thread["thread_id"]}


@router.get("/threads", response_model=list[ThreadInfo])
def get_threads(limit: int = THREAD_LIMIT):
    return thread_store.list_threads(limit=limit)


@router.get("/threads/{thread_id}/messages", response_model=ThreadMessagesResponse)
def get_thread_history(thread_id: str):
    if not thread_store.get_thread(thread_id):
        raise HTTPException(status_code=404, detail="Thread not found.")

    return {
        "thread_id": thread_id,
        "messages": get_thread_messages(thread_id),
    }


@router.delete("/threads/{thread_id}", response_model=DeleteThreadResponse)
def delete_thread_endpoint(thread_id: str):
    if not thread_store.get_thread(thread_id):
        raise HTTPException(status_code=404, detail="Thread not found.")

    try:
        delete_thread_chunks(thread_id)
        delete_thread_state(thread_id)
        thread_store.delete_thread(thread_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        logger.exception("Thread delete failed for %r", thread_id)
        raise HTTPException(status_code=500, detail="Thread delete failed.")

    return {"thread_id": thread_id, "message": "Thread deleted."}


@router.post("/upload-pdf", response_model=PdfUploadResponse)
async def upload_pdf(
    file: UploadFile = File(...),
    thread_id: str = Form(...),
):
    if not thread_id.strip():
        raise HTTPException(status_code=422, detail="thread_id is required.")

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file.")

    content = await file.read(MAX_PDF_SIZE + 1)
    if len(content) > MAX_PDF_SIZE:
        raise HTTPException(status_code=413, detail="PDF size must be 10 MB or less.")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF.")

    temp_path = None
    try:
        with NamedTemporaryFile(suffix=".pdf", delete=False) as temp_file:
            temp_file.write(content)
            temp_path = temp_file.name

        thread_store.ensure_thread(thread_id)

        text = await run_in_threadpool(extract_text_from_pdf, temp_path)
        source = f"pdf:{file.filename}"
        chunks_stored = await run_in_threadpool(
            ingest_text, text, source, thread_id
        )

        thread_store.add_source(thread_id, source)
        thread_store.touch_thread(thread_id, title=file.filename)

        return {
            "filename": file.filename,
            "source": source,
            "thread_id": thread_id,
            "characters_extracted": len(text),
            "chunks_stored": chunks_stored,
            "text_preview": text[:2000],
            "message": "PDF text extracted and stored in the RAG system.",
        }
    except (ValueError, pymupdf.FileDataError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("PDF processing failed for %r", file.filename)
        raise HTTPException(
            status_code=500,
            detail=f"PDF processing failed: {exc}",
        ) from exc
    finally:
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)


@router.post("/scrape-url", response_model=UrlProcessResponse)
def scrape_url(request: URLRequest):
    url = str(request.url)
    try:
        thread_store.ensure_thread(request.thread_id)

        text = extract_text_from_url(url)
        chunks_stored = ingest_text(text, url, request.thread_id)

        thread_store.add_source(request.thread_id, url)
        thread_store.touch_thread(request.thread_id, title=url[:60])

        return {
            "url": url,
            "thread_id": request.thread_id,
            "characters_extracted": len(text),
            "chunks_stored": chunks_stored,
            "text_preview": text[:2000],
            "message": "Webpage text extracted and stored in the RAG system.",
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Webpage processing failed for %r", url)
        raise HTTPException(
            status_code=502,
            detail=f"Webpage processing failed: {exc}",
        ) from exc


@router.post("/query-rag", response_model=QueryResponse)
def query_rag_endpoint(request: QueryRequest):
    try:
        thread_store.ensure_thread(request.thread_id)

        result = query_rag(
            question=request.question,
            thread_id=request.thread_id,
            source=request.source,
            use_web_search=request.use_web_search,
        )

        thread_store.touch_thread(
            request.thread_id,
            title=request.question.strip()[:60],
        )
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception(
            "RAG query failed for question=%r thread=%r source=%r",
            request.question,
            request.thread_id,
            request.source,
        )
        raise HTTPException(
            status_code=500,
            detail=f"RAG query failed: {exc}",
        ) from exc
