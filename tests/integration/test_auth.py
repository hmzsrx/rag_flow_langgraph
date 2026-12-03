def test_protected_endpoints_require_token(auth_client):
    response = auth_client.get("/api/v1/threads")
    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"

    bearer = auth_client.get(
        "/api/v1/threads",
        headers={"Authorization": "Bearer secret-token"},
    )
    assert bearer.status_code == 200

    api_key = auth_client.get(
        "/api/v1/threads",
        headers={"X-API-Key": "secret-token"},
    )
    assert api_key.status_code == 200

    wrong = auth_client.get(
        "/api/v1/threads",
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert wrong.status_code == 401


def test_health_stays_public_when_auth_is_enabled(auth_client):
    assert auth_client.get("/health").status_code == 200
    assert auth_client.get("/health/ready").status_code == 200
