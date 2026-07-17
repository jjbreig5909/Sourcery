import pytest
from pydantic import ValidationError

from sourcery.config import Settings


def test_database_url_is_required(monkeypatch):
    monkeypatch.delenv("SOURCERY_DATABASE_URL", raising=False)

    with pytest.raises(ValidationError):
        Settings()
