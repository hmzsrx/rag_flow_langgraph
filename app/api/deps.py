"""FastAPI dependency providers."""

from __future__ import annotations

import secrets
from typing import Annotated

from fastapi import Depends, Request

from app.container import AppContainer
from app.core.exceptions import AuthenticationError


def get_container(request: Request) -> AppContainer:
    return request.app.state.container


ContainerDep = Annotated[AppContainer, Depends(get_container)]


def require_auth(request: Request, container: ContainerDep) -> None:
    """Enforce a bearer token when ``API_TOKEN`` is configured."""
    token = container.settings.api_token
    if token is None:
        return

    provided = ""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        provided = header[7:].strip()
    if not provided:
        provided = request.headers.get("x-api-key", "").strip()

    if not provided or not secrets.compare_digest(
        provided,
        token.get_secret_value(),
    ):
        raise AuthenticationError()
