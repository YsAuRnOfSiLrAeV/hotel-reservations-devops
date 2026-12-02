import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    # PostgreSQL
    db_host: str = os.getenv("DB_HOST", "localhost")
    db_port: int = int(os.getenv("DB_PORT", "5432"))
    db_name: str = os.getenv("DB_NAME", "reservations_db")
    db_user: str = os.getenv("DB_USER", "postgres")
    db_password: str = os.getenv("DB_PASSWORD", "postgres")

    # Kafka
    kafka_bootstrap_servers: str = os.getenv(
        "KAFKA_BOOTSTRAP_SERVERS",
        "localhost:9092",
    )
    kafka_reservations_topic: str = os.getenv(
        "KAFKA_RESERVATIONS_TOPIC",
        "reservations",
    )
    # How long send() may block waiting for broker metadata. Kept short so a
    # Kafka outage fails the request fast instead of hanging for 60 s.
    kafka_max_block_ms: int = int(os.getenv("KAFKA_MAX_BLOCK_MS", "3000"))

    # Services settings
    reservation_service_port: int = int(
        os.getenv("RESERVATION_SERVICE_PORT", "8000")
    )
    audit_service_group_id: str = os.getenv(
        "AUDIT_SERVICE_GROUP_ID",
        "audit-service",
    )

    @property
    def database_url(self) -> str:
        """
        URL connection to PostgreSQL for SQLAlchemy.
        Template: postgresql+psycopg://user:password@host:port/dbname
        """
        return (
            f"postgresql+psycopg://{self.db_user}:{self.db_password}@{self.db_host}:{self.db_port}/{self.db_name}"
        )

_settings = Settings()

def get_settings() -> Settings:
    """
    Returns singleton-entity of settings not to create a new one for each time
    """
    return _settings
