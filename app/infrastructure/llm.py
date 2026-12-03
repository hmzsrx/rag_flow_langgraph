"""Groq chat-model factory."""

from __future__ import annotations

from langchain_groq import ChatGroq

from app.config import Settings


def build_chat_model(settings: Settings) -> ChatGroq:
    """Build the chat model used by the answer node and the job-search agent."""
    return ChatGroq(
        model=settings.groq_model,
        api_key=settings.require_secret("groq_api_key"),
        timeout=settings.groq_timeout_seconds,
        max_retries=settings.groq_max_retries,
    )
