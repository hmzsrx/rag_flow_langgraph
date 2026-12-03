def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.2.0"}


def test_readiness(client):
    response = client.get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"] == {
        "thread_db": True,
        "checkpointer": True,
        "vector_store": True,
        "groq_api_key": True,
        "google_api_key": True,
        "exa_api_key": False,
    }


def test_home(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "running" in response.json()["message"]
