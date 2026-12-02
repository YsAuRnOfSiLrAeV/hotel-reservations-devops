import json
from typing import Any, Dict, Optional

from kafka import KafkaProducer

from app.common.config import get_settings

settings = get_settings()

# Global producer initialized in a lazy way
# not to create a new one every time
_producer: Optional[KafkaProducer] = None


def get_kafka_producer() -> KafkaProducer:
    """
    Returns singleton KafkaProducer.
    Creates it if it doesn't exist.
    """
    global _producer

    if _producer is None:
        _producer = KafkaProducer(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            max_block_ms=settings.kafka_max_block_ms,
            # Use default=str so that datetime and other non-JSON-serializable
            # objects are converted to strings (e.g. ISO format) before sending.
            value_serializer=lambda v: json.dumps(v, default=str).encode("utf-8"),
            key_serializer=lambda v: v.encode("utf-8") if v is not None else None,
        )

    return _producer


def publish_reservation_event(
    event: Dict[str, Any],
    key: Optional[str] = None,
    topic: Optional[str] = None,
) -> None:
    """
    Sends a reservation event to Kafka.

    :param event: Dictionary with event data (will be serialized to JSON).
    :param key: Message key (e.g. reservation_id) for partitioning.
    :param topic: Topic name (default from config).
    """
    producer = get_kafka_producer()
    target_topic = topic or settings.kafka_reservations_topic

    producer.send(
        topic=target_topic,
        key=key,
        value=event,
    )
