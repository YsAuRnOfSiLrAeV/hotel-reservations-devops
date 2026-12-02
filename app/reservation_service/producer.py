from typing import Any, Dict, Optional

from app.common.kafka import publish_reservation_event
from app.reservation_service.schemas import ReservationCreate


def build_reservation_created_event(
    payload: ReservationCreate,
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Builds the payload of the reservation created event.
    """
    # Create data dict
    data = payload.model_dump()
    data["event_type"] = "reservation_created"
    if correlation_id is not None:
        data["correlation_id"] = correlation_id
    return data


def send_reservation_created_event(
    payload: ReservationCreate,
    correlation_id: Optional[str] = None,
) -> None:
    """
    Sends the reservation created event to Kafka.
    """
    event = build_reservation_created_event(payload, correlation_id)
    publish_reservation_event(
        event=event,
        key=payload.reservation_id,
    )
