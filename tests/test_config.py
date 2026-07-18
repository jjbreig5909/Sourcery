import pytest
from pydantic import ValidationError

from sourcery.config import Settings


def test_database_url_is_required(monkeypatch):
    monkeypatch.delenv("SOURCERY_DATABASE_URL", raising=False)

    with pytest.raises(ValidationError):
        Settings()


def test_worker_settings_have_bounded_defaults():
    settings = Settings(database_url="postgresql+psycopg://fixture/fixture")

    assert settings.job_lease_seconds == 300
    assert settings.worker_poll_seconds == 2.0
    assert settings.worker_id is None
