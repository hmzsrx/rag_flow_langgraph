def test_create_list_history_delete(client):
    created = client.post("/api/v1/threads")
    assert created.status_code == 201
    thread_id = created.json()["thread_id"]

    listed = client.get("/api/v1/threads")
    assert listed.status_code == 200
    assert any(item["thread_id"] == thread_id for item in listed.json())

    history = client.get(f"/api/v1/threads/{thread_id}/messages")
    assert history.status_code == 200
    payload = history.json()
    assert payload["thread_id"] == thread_id
    assert [message["role"] for message in payload["messages"]] == [
        "user",
        "assistant",
    ]

    deleted = client.delete(f"/api/v1/threads/{thread_id}")
    assert deleted.status_code == 200
    assert deleted.json()["message"] == "Thread deleted."
    assert client.get(f"/api/v1/threads/{thread_id}/messages").status_code == 404

    container = client.app.state.container
    assert thread_id in container.vector_store.deleted
    assert thread_id in container.checkpointer.deleted


def test_legacy_thread_paths(client):
    created = client.post("/threads")
    assert created.status_code == 201
    assert client.get("/threads").status_code == 200


def test_missing_thread_error_shape(client):
    response = client.get("/api/v1/threads/missing/messages")
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "thread_not_found"
    assert body["request_id"]
    assert response.headers["x-request-id"] == body["request_id"]


def test_limit_validation(client):
    assert client.get("/api/v1/threads", params={"limit": 0}).status_code == 422
