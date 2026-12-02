import json
from typing import Any, Dict, Optional

from kafka import KafkaConsumer
from sqlalchemy.orm import Session

from app.common.config import get_settings
from app.common.db import SessionLocal
from app.audit_service.models import ReservationAudit
from app.audit_service.repository import create_audit_entry

from app.common.logging import logger

settings = get_settings()


def _build_consumer() -> KafkaConsumer:
    """
    Creates KafkaConsumer for the reservations topic.
    """
    consumer = KafkaConsumer(
        settings.kafka_reservations_topic,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=settings.audit_service_group_id,
        auto_offset_reset="earliest",   # Start from beginning if group has no committed offsets
        enable_auto_commit=True,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        key_deserializer=lambda v: v.decode("utf-8") if v is not None else None,
        api_version=(0, 10),  # Skip broker version autodetection on startup
    )
    return consumer


def _extract_correlation_id(message: Dict[str, Any]) -> Optional[str]:
    return message.get("correlation_id")


def process_message(db: Session, message: Dict[str, Any], key: Optional[str]) -> None:
    """
    Processes one message from Kafka and writes an audit entry.
    """
    reservation_id = message.get("reservation_id") or key
    event_type = message.get("event_type", "reservation_event")
    correlation_id = _extract_correlation_id(message)

    audit = ReservationAudit(
        reservation_id=reservation_id or "",
        event_type=event_type,
        status="success",
        payload=message,
        error_message=None,
        correlation_id=correlation_id,
    )

    create_audit_entry(db, audit)
    db.commit()


def run_consumer() -> None:
    """
    Starts an infinite loop of the consumer.
    Use it from a separate process/script.
    """
    consumer = _build_consumer()

    logger.info("audit_consumer_started", topic=settings.kafka_reservations_topic)

    for msg in consumer:
        db = SessionLocal()
        msg_logger = logger # Basic logger in case of early exception
        try:
            value: Dict[str, Any] = msg.value
            key: Optional[str] = msg.key

            correlation_id = value.get("correlation_id")
            reservation_id = value.get("reservation_id") or key

            msg_logger = logger.bind(
                correlation_id=correlation_id,
                reservation_id=reservation_id,
            )
            msg_logger.info("audit_message_received")

            process_message(db, value, key)
            msg_logger.info("audit_entry_persisted")
        except Exception:
            db.rollback()
            msg_logger.exception("audit_processing_error")
        finally:
            db.close()
