from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session

from app.common.config import get_settings

settings = get_settings()


class Base(DeclarativeBase):
    """
    Base class for all ORM models.
    We will inherit from this class for our tables.
    """
    pass


# Engine for DB connection
engine = create_engine(
    settings.database_url,
    echo=False,
    future=True,
)

# Session factory - to create new a session for each request
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """
    Dependency for FastAPI: returns DB session and ensures its closing
    """
    db = SessionLocal()
    try:
        yield db    # Allows to use the session in the request and to close it after
    finally:
        db.close()

def init_db() -> None:
    # Import models, so they are executed and tables are written to Base.metadata
    from app.reservation_service import models as reservation_models   # noqa: F401
    from app.audit_service import models as audit_models   # noqa: F401

    # Create all tables
    Base.metadata.create_all(bind=engine)

if __name__ == "__main__":
    # Allows to create the schema by command:
    # python -m app.common.db
    # Under -m this file runs as __main__, while the models register on the Base of the
    # imported app.common.db module. Call init_db from that module so create_all sees them.
    from app.common import db as imported_db

    imported_db.init_db()
