def test_upload_pdf_indexes_document(client):
    response = client.post(
        "/api/v1/upload-pdf",
        files={"file": ("resume.pdf", b"%PDF-1.4 fake", "application/pdf")},
        data={"thread_id": "thread-1"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["filename"] == "resume.pdf"
    assert body["source"] == "pdf:resume.pdf"
    assert body["chunks_stored"] == 2
    assert body["characters_extracted"] > 0

    container = client.app.state.container
    assert container.vector_store.ingested[0][1] == "pdf:resume.pdf"


def test_upload_rejects_non_pdf(client):
    response = client.post(
        "/api/v1/upload-pdf",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        data={"thread_id": "thread-1"},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "unsupported_document"


def test_upload_rejects_invalid_pdf_magic(client):
    response = client.post(
        "/api/v1/upload-pdf",
        files={"file": ("resume.pdf", b"not a pdf", "application/pdf")},
        data={"thread_id": "thread-1"},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "unsupported_document"


def test_upload_rejects_oversized_pdf(client):
    content = b"%PDF-" + b"a" * 1020
    response = client.post(
        "/api/v1/upload-pdf",
        files={"file": ("resume.pdf", content, "application/pdf")},
        data={"thread_id": "thread-1"},
    )
    assert response.status_code == 413
    assert response.json()["code"] == "document_too_large"


def test_upload_requires_thread_id(client):
    response = client.post(
        "/api/v1/upload-pdf",
        files={"file": ("resume.pdf", b"%PDF-1.4", "application/pdf")},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_scrape_url_indexes_page(client):
    response = client.post(
        "/api/v1/scrape-url",
        json={"url": "https://example.com/job", "thread_id": "thread-1"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["url"] == "https://example.com/job"
    assert body["chunks_stored"] == 2

    container = client.app.state.container
    assert container.vector_store.ingested[0][1] == "https://example.com/job"


def test_scrape_url_rejects_invalid_url(client):
    response = client.post(
        "/api/v1/scrape-url",
        json={"url": "not a url", "thread_id": "thread-1"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


def test_legacy_document_paths(client):
    response = client.post(
        "/scrape-url",
        json={"url": "https://example.com/job", "thread_id": "thread-1"},
    )
    assert response.status_code == 200
