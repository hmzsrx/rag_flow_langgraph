"""Webpage text extraction with SSRF protection and size limits."""

from __future__ import annotations

import ipaddress
import logging
import socket
from urllib.parse import urljoin, urlparse

import requests
import trafilatura

from app.config import Settings
from app.core.exceptions import (
    DocumentExtractionError,
    DocumentTooLargeError,
    ExternalServiceError,
    InvalidInputError,
)

logger = logging.getLogger(__name__)

MAX_REDIRECTS = 5
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,*/*;q=0.8"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Upgrade-Insecure-Requests": "1",
}


def validate_public_url(url: str, *, allow_private: bool = False) -> None:
    """Reject non-HTTP URLs and hosts that resolve to private/reserved IPs."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise InvalidInputError("Only http and https URLs are supported.")
    if not parsed.hostname:
        raise InvalidInputError("Invalid URL provided.")

    if allow_private:
        return

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        addresses = {
            info[4][0]
            for info in socket.getaddrinfo(
                parsed.hostname,
                port,
                type=socket.SOCK_STREAM,
            )
        }
    except (socket.gaierror, OSError) as exc:
        raise InvalidInputError("The URL hostname could not be resolved.") from exc

    for address in addresses:
        try:
            ip = ipaddress.ip_address(str(address).split("%")[0])
        except ValueError:
            continue
        if not ip.is_global:
            raise InvalidInputError(
                "The URL points to a private, loopback or reserved address."
            )


def _download(url: str, *, settings: Settings) -> tuple[str, str]:
    """Download a page, validating every redirect target."""
    current_url = url

    for _ in range(MAX_REDIRECTS + 1):
        validate_public_url(
            current_url,
            allow_private=settings.allow_private_urls,
        )
        try:
            with requests.get(
                current_url,
                headers=REQUEST_HEADERS,
                timeout=settings.scrape_timeout_seconds,
                allow_redirects=False,
                stream=True,
            ) as response:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise ExternalServiceError(
                            "The website returned an invalid redirect."
                        )
                    current_url = urljoin(current_url, location)
                    continue

                if response.status_code == 403:
                    raise DocumentExtractionError(
                        "This website is blocking automated access. Try another URL."
                    )
                if response.status_code >= 400:
                    raise DocumentExtractionError(
                        f"The website returned HTTP {response.status_code}."
                    )

                declared_length = response.headers.get("content-length")
                if declared_length:
                    try:
                        if int(declared_length) > settings.scrape_max_bytes:
                            raise DocumentTooLargeError(
                                "The webpage is too large to ingest."
                            )
                    except ValueError:
                        pass

                buffer = bytearray()
                for chunk in response.iter_content(chunk_size=64 * 1024):
                    buffer.extend(chunk)
                    if len(buffer) > settings.scrape_max_bytes:
                        raise DocumentTooLargeError(
                            "The webpage is too large to ingest."
                        )

                encoding = response.encoding
                if not encoding or encoding.lower() == "iso-8859-1":
                    encoding = "utf-8"
                return response.url, bytes(buffer).decode(
                    encoding,
                    errors="replace",
                )
        except requests.RequestException as exc:
            raise ExternalServiceError(
                f"Failed to download content from the URL: {exc}"
            ) from exc

    raise ExternalServiceError("The URL redirected too many times.")


def extract_text_from_url(url: str, *, settings: Settings) -> str:
    """Download a page and return its readable article text."""
    final_url, html = _download(url, settings=settings)
    text = trafilatura.extract(
        html,
        url=final_url,
        include_comments=False,
        include_tables=False,
    )

    if not text or not text.strip():
        raise DocumentExtractionError("No readable text was found at the provided URL.")
    return text
