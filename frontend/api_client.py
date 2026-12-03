"""HTTP client for the job-assistant backend."""

from __future__ import annotations

from typing import Any

import requests

DEFAULT_TIMEOUT = 180.0
INGEST_TIMEOUT = 600.0


class ApiError(RuntimeError):
    """Raised when the backend returns a non-2xx response."""

    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"Backend error ({status_code}): {detail}")


class ApiClient:
    def __init__(
        self,
        base_url: str,
        token: str | None = None,
        *,
        request_timeout: float = DEFAULT_TIMEOUT,
        ingest_timeout: float = INGEST_TIMEOUT,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._token = token
        self._request_timeout = request_timeout
        self._ingest_timeout = ingest_timeout

    def _headers(self) -> dict[str, str]:
        if self._token:
            return {"Authorization": f"Bearer {self._token}"}
        return {}

    def _handle(self, response: requests.Response) -> Any:
        if not response.ok:
            try:
                detail = response.json().get("detail", response.text)
            except ValueError:
                detail = response.text
            raise ApiError(response.status_code, str(detail))
        return response.json()

    def create_thread(self) -> str:
        response = requests.post(
            f"{self.base_url}/api/v1/threads",
            headers=self._headers(),
            timeout=self._request_timeout,
        )
        return self._handle(response)["thread_id"]

    def list_threads(self) -> list[dict]:
        response = requests.get(
            f"{self.base_url}/api/v1/threads",
            headers=self._headers(),
            timeout=self._request_timeout,
        )
        return self._handle(response)

    def thread_messages(self, thread_id: str) -> list[dict]:
        response = requests.get(
            f"{self.base_url}/api/v1/threads/{thread_id}/messages",
            headers=self._headers(),
            timeout=self._request_timeout,
        )
        return self._handle(response).get("messages", [])

    def delete_thread(self, thread_id: str) -> dict:
        response = requests.delete(
            f"{self.base_url}/api/v1/threads/{thread_id}",
            headers=self._headers(),
            timeout=self._request_timeout,
        )
        return self._handle(response)

    def upload_pdf(
        self,
        thread_id: str,
        filename: str,
        content: bytes,
    ) -> dict:
        response = requests.post(
            f"{self.base_url}/api/v1/upload-pdf",
            headers=self._headers(),
            files={"file": (filename, content, "application/pdf")},
            data={"thread_id": thread_id},
            timeout=self._ingest_timeout,
        )
        return self._handle(response)

    def scrape_url(self, thread_id: str, url: str) -> dict:
        response = requests.post(
            f"{self.base_url}/api/v1/scrape-url",
            headers=self._headers(),
            json={"url": url, "thread_id": thread_id},
            timeout=self._ingest_timeout,
        )
        return self._handle(response)

    def query(
        self,
        question: str,
        thread_id: str,
        source: str | None = None,
        use_web_search: bool | None = None,
    ) -> dict:
        response = requests.post(
            f"{self.base_url}/api/v1/query-rag",
            headers=self._headers(),
            json={
                "question": question,
                "thread_id": thread_id,
                "source": source or None,
                "use_web_search": use_web_search,
            },
            timeout=self._request_timeout,
        )
        return self._handle(response)
