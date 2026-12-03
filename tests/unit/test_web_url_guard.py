import socket

import pytest

from app.core.exceptions import InvalidInputError
from app.infrastructure.extractors.web import validate_public_url


def fake_resolution(address: str):
    def resolve(*args, **kwargs):
        return [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                6,
                "",
                (address, 80),
            )
        ]

    return resolve


def test_rejects_loopback(monkeypatch):
    monkeypatch.setattr(
        "app.infrastructure.extractors.web.socket.getaddrinfo",
        fake_resolution("127.0.0.1"),
    )
    with pytest.raises(InvalidInputError):
        validate_public_url("http://example.com")


def test_rejects_metadata_address(monkeypatch):
    monkeypatch.setattr(
        "app.infrastructure.extractors.web.socket.getaddrinfo",
        fake_resolution("169.254.169.254"),
    )
    with pytest.raises(InvalidInputError):
        validate_public_url("http://example.com")


def test_allows_public_address(monkeypatch):
    monkeypatch.setattr(
        "app.infrastructure.extractors.web.socket.getaddrinfo",
        fake_resolution("93.184.216.34"),
    )
    validate_public_url("https://example.com")


def test_allow_private_skips_resolution(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("resolution should not run")

    monkeypatch.setattr(
        "app.infrastructure.extractors.web.socket.getaddrinfo",
        fail,
    )
    validate_public_url("http://localhost", allow_private=True)


def test_rejects_non_http_scheme():
    with pytest.raises(InvalidInputError):
        validate_public_url("ftp://example.com")


def test_rejects_unresolvable_host(monkeypatch):
    def fail(*args, **kwargs):
        raise socket.gaierror("no such host")

    monkeypatch.setattr(
        "app.infrastructure.extractors.web.socket.getaddrinfo",
        fail,
    )
    with pytest.raises(InvalidInputError):
        validate_public_url("http://does-not-exist.test")


def test_rejects_missing_hostname():
    with pytest.raises(InvalidInputError):
        validate_public_url("http://")
