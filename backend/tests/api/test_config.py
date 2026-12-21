import pytest

from app.config import database_url

POSTGRES_VARS = ("POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "POSTGRES_HOST")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DATABASE_URL", *POSTGRES_VARS, "POSTGRES_PORT"):
        monkeypatch.delenv(name, raising=False)


def test_local_defaults_need_no_env() -> None:
    assert database_url() == "postgresql+psycopg://flamme:flamme@db:5432/flamme"


def test_password_comes_from_env_and_is_url_quoted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POSTGRES_USER", "race")
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss:w/rd")
    monkeypatch.setenv("POSTGRES_DB", "tour")
    assert database_url() == "postgresql+psycopg://race:p%40ss%3Aw%2Frd@db:5432/tour"


def test_database_url_wins_when_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POSTGRES_PASSWORD", "ignored")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://a:b@h:1/d")
    assert database_url() == "postgresql+psycopg://a:b@h:1/d"
