"""Thread management endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from app.api.deps import ContainerDep, require_auth
from app.api.schemas.common import ErrorResponse
from app.api.schemas.threads import (
    CreateThreadResponse,
    DeleteThreadResponse,
    ThreadInfo,
    ThreadMessage,
    ThreadMessagesResponse,
)

router = APIRouter(
    prefix="/threads",
    tags=["threads"],
    dependencies=[Depends(require_auth)],
)

ThreadId = Annotated[str, Path(min_length=1, max_length=100)]


@router.post(
    "",
    response_model=CreateThreadResponse,
    status_code=201,
    summary="Create a chat thread",
)
def create_thread(container: ContainerDep) -> CreateThreadResponse:
    thread = container.threads.create()
    return CreateThreadResponse(thread_id=thread.thread_id)


@router.get(
    "",
    response_model=list[ThreadInfo],
    summary="List chat threads",
)
def list_threads(
    container: ContainerDep,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[ThreadInfo]:
    return [
        ThreadInfo(**record.to_dict())
        for record in container.threads.list_threads(limit=limit)
    ]


@router.get(
    "/{thread_id}/messages",
    response_model=ThreadMessagesResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Load a thread's message history",
)
async def get_thread_history(
    thread_id: ThreadId,
    container: ContainerDep,
) -> ThreadMessagesResponse:
    messages = await container.threads.messages(thread_id)
    return ThreadMessagesResponse(
        thread_id=thread_id,
        messages=[ThreadMessage(**message) for message in messages],
    )


@router.delete(
    "/{thread_id}",
    response_model=DeleteThreadResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Delete a thread, its chunks and its checkpoints",
)
def delete_thread(
    thread_id: ThreadId,
    container: ContainerDep,
) -> DeleteThreadResponse:
    container.threads.delete(thread_id)
    return DeleteThreadResponse(
        thread_id=thread_id,
        message="Thread deleted.",
    )
