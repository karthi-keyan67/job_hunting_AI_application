import pytest

from app.core.config import Settings, normalize_database_url


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            "postgresql://user:secret@host:5432/job_hunting",
            "postgresql+asyncpg://user:secret@host:5432/job_hunting",
        ),
        (
            "postgres://user:secret@host:5432/job_hunting",
            "postgresql+asyncpg://user:secret@host:5432/job_hunting",
        ),
        (
            "postgresql+asyncpg://user:secret@host:5432/job_hunting",
            "postgresql+asyncpg://user:secret@host:5432/job_hunting",
        ),
        (
            "postgresql+psycopg://user:secret@host:5432/job_hunting",
            "postgresql+psycopg://user:secret@host:5432/job_hunting",
        ),
    ],
)
def test_normalize_database_url(raw, expected):
    assert normalize_database_url(raw) == expected


def test_settings_resolved_database_url_normalizes_provider_url():
    settings = Settings(
        database_url="postgresql://user:secret@host:5432/job_hunting",
        _env_file=None,
    )
    assert (
        settings.resolved_database_url
        == "postgresql+asyncpg://user:secret@host:5432/job_hunting"
    )
