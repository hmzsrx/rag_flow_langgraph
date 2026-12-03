import pytest
from pydantic import ValidationError

from app.config import Settings


def test_defaults():
    settings = Settings(_env_file=None)
    assert settings.chunk_size == 1000
    assert settings.chunk_overlap == 150
    assert settings.retrieval_top_k == 3
    assert settings.log_level == "INFO"
    assert settings.cors_origins == []


def test_paths_resolve_against_data_dir(tmp_path):
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path,
        chroma_dir="chroma_db",
        thread_db_path="state.sqlite",
        checkpoint_db_path="cp.sqlite",
    )
    assert settings.chroma_path == (tmp_path / "chroma_db").resolve()
    assert settings.thread_db == (tmp_path / "state.sqlite").resolve()
    assert settings.checkpoint_db == (tmp_path / "cp.sqlite").resolve()


def test_empty_secrets_become_none():
    settings = Settings(
        _env_file=None,
        groq_api_key="",
        google_api_key="",
        exa_api_key="",
        api_token="",
    )
    assert settings.groq_api_key is None
    assert settings.google_api_key is None
    assert settings.exa_api_key is None
    assert settings.api_token is None


def test_cors_origins_are_split():
    settings = Settings(
        _env_file=None,
        cors_origins="http://a.test, http://b.test",
    )
    assert settings.cors_origins == ["http://a.test", "http://b.test"]


def test_invalid_chunk_overlap_is_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, chunk_size=100, chunk_overlap=100)


def test_invalid_log_level_is_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, log_level="verbose")


def test_secret_values_are_masked():
    settings = Settings(_env_file=None, groq_api_key="super-secret")
    assert "super-secret" not in repr(settings)
    assert settings.groq_api_key.get_secret_value() == "super-secret"
