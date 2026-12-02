from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.common.db import Base, get_db
from app.reservation_service.main import app


# Test DB: SQLite file-based (persisted on disk)
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# scope="session" means that the fixture will be run once for the entire session
@pytest.fixture(scope="session", autouse=True)
def create_test_db() -> Generator[None, None, None]:
    """Creates all tables once for the entire session of tests."""
    # Imports for models to be executed for sure and tables to be written to Base.metadata
    import app.reservation_service.models   # noqa: F401
    import app.audit_service.models # noqa: F401

    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session() -> Generator:
    """A separate SQLAlchemy session for each test."""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db_session, monkeypatch) -> Generator[TestClient, None, None]:
    """
    TestClient with a replacement of the get_db dependency
    and a mock of the Kafka producer.
    """

    # This factory was created, because dependency_overrides expects a callable,
    # but not a ready-made session value.
    def override_get_db() -> Generator:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db

    # Mock the Kafka sending, so that there is no real connection in the tests
    from app.reservation_service import api as reservation_api

    def fake_send_reservation_created_event(
        payload,
        correlation_id: str | None = None,
    ) -> None:
        return None

    monkeypatch.setattr(
        reservation_api,
        "send_reservation_created_event",
        fake_send_reservation_created_event,
    )

    # Return the TestClient instance to our tests
    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
