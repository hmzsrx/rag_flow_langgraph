from app.core.exceptions import ExternalServiceError


def test_query_returns_answer_jobs_and_context(client):
    response = client.post(
        "/api/v1/query-rag",
        json={"question": "What skills do I have?", "thread_id": "t1"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Test answer."
    assert body["context"] == ["document chunk"]
    assert body["jobs"][0]["title"] == "AI Engineer"
    assert body["thread_id"] == "t1"

    calls = client.app.state.container.workflow.calls
    assert calls[0]["use_web_search"] is None


def test_query_forwards_source_and_override(client):
    response = client.post(
        "/api/v1/query-rag",
        json={
            "question": "Find jobs",
            "thread_id": "t2",
            "source": "pdf:resume.pdf",
            "use_web_search": True,
        },
    )
    assert response.status_code == 200

    call = client.app.state.container.workflow.calls[0]
    assert call["source"] == "pdf:resume.pdf"
    assert call["use_web_search"] is True


def test_legacy_query_endpoint_still_works(client):
    """Regression test for the original coroutine-never-awaited bug."""
    response = client.post(
        "/query-rag",
        json={"question": "hello", "thread_id": "t3"},
    )
    assert response.status_code == 200
    assert response.json()["answer"] == "Test answer."


def test_query_validation_error_shape(client):
    response = client.post(
        "/api/v1/query-rag",
        json={"question": "", "thread_id": "t1"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["errors"]


def test_query_external_failure_maps_to_502(client):
    client.app.state.container.workflow.fail_with = ExternalServiceError(
        "upstream unavailable"
    )
    response = client.post(
        "/api/v1/query-rag",
        json={"question": "hello", "thread_id": "t4"},
    )
    assert response.status_code == 502
    assert response.json()["code"] == "external_service_error"
