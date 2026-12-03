from unittest.mock import Mock

import pytest
import requests

from frontend.api_client import ApiClient, ApiError


def fake_response(status: int = 200, payload=None) -> Mock:
    response = Mock(spec=requests.Response)
    response.status_code = status
    response.ok = status < 400
    response.json.return_value = payload if payload is not None else {}
    response.text = "" if payload is None else str(payload)
    return response


def test_create_thread_uses_v1_and_sends_token(monkeypatch):
    client = ApiClient("http://backend", token="secret")
    captured = {}

    def fake_post(url, headers=None, timeout=None):
        captured.update(url=url, headers=headers, timeout=timeout)
        return fake_response(201, {"thread_id": "abc"})

    monkeypatch.setattr("frontend.api_client.requests.post", fake_post)

    assert client.create_thread() == "abc"
    assert captured["url"] == "http://backend/api/v1/threads"
    assert captured["headers"] == {"Authorization": "Bearer secret"}


def test_error_response_raises_api_error(monkeypatch):
    client = ApiClient("http://backend")

    def fake_get(url, headers=None, timeout=None):
        return fake_response(404, {"detail": "Thread not found."})

    monkeypatch.setattr("frontend.api_client.requests.get", fake_get)

    with pytest.raises(ApiError) as exc_info:
        client.thread_messages("missing")

    assert exc_info.value.status_code == 404
    assert "Thread not found." in str(exc_info.value)


def test_query_forwards_source_and_override(monkeypatch):
    client = ApiClient("http://backend")
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured.update(url=url, json=json)
        return fake_response(200, {"answer": "ok"})

    monkeypatch.setattr("frontend.api_client.requests.post", fake_post)

    client.query(
        "q",
        "thread-1",
        source="pdf:a.pdf",
        use_web_search=False,
    )

    assert captured["url"].endswith("/api/v1/query-rag")
    assert captured["json"] == {
        "question": "q",
        "thread_id": "thread-1",
        "source": "pdf:a.pdf",
        "use_web_search": False,
    }
