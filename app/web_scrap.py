from urllib.parse import urlparse

import requests
import trafilatura


REQUEST_TIMEOUT = 20

HEADERS = {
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


def extract_text_from_url(url: str) -> str:
    """Extract readable text from a URL using trafilatura library."""

    parsed_url = urlparse(url)
    if not parsed_url.scheme or not parsed_url.netloc:
        raise ValueError("Invalid URL provided.")

    if not parsed_url.hostname:
        raise ValueError("URL does not contain a valid hostname.")

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=True,
        )
    except requests.RequestException as exc:
        raise ValueError(
            f"Failed to download content from the URL: {exc}"
        ) from exc

    if response.status_code == 403:
        raise ValueError(
            "This website is blocking automated access "
            "(bot protection). Try another URL or disable "
            "bot protection for this deployment."
        )

    if response.status_code >= 400:
        raise ValueError(
            f"The website returned HTTP {response.status_code}."
        )

    text = trafilatura.extract(
        response.text,
        url=response.url,
        include_comments=False,
        include_tables=False,
    )

    if not text or not text.strip():
        raise ValueError("No readable text found at the provided URL.")

    return text
