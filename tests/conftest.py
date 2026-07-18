import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from sourcery.database import Database
from sourcery.models import Base


@pytest.fixture
def database():
    application_url = make_url(os.environ["SOURCERY_DATABASE_URL"])
    test_url = make_url(os.environ.get("SOURCERY_TEST_DATABASE_URL", str(application_url.set(database="sourcery_test"))))
    if not test_url.database or not test_url.database.endswith("_test"):
        raise RuntimeError("Sourcery tests refuse to run against a database whose name does not end in _test")
    admin_engine = create_engine(test_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as connection:
        exists = connection.scalar(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": test_url.database})
        if not exists:
            connection.exec_driver_sql(f'CREATE DATABASE "{test_url.database}"')
    admin_engine.dispose()
    database = Database(test_url.render_as_string(hide_password=False))
    Base.metadata.drop_all(database.engine)
    with database.engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
    Base.metadata.create_all(database.engine)
    yield database
    Base.metadata.drop_all(database.engine)
