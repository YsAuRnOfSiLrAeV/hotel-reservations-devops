import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Header
from kafka.errors import KafkaError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.common.db import get_db
from app.reservation_service import models, repository, schemas
from app.reservation_service.producer import send_reservation_created_event

from app.common.logging import logger

router = APIRouter(prefix="/reservations", tags=["reservations"])


@router.get("/{reservation_id}", response_model=schemas.ReservationDetails)
def get_reservation(
    reservation_id: str,
    db: Session = Depends(get_db),
) -> schemas.ReservationDetails:
    """Returns one reservation by its external reservation_id, or 404."""
    reservation = repository.get_reservation_by_reservation_id(db=db, reservation_id=reservation_id)
    if reservation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reservation not found")

    return schemas.ReservationDetails(
        reservation_id=reservation.reservation_id,
        room=reservation.room,
        start_time=reservation.start_time,
        end_time=reservation.end_time,
        guest=schemas.Guest(
            first_name=reservation.guest_first_name,
            last_name=reservation.guest_last_name,
            email=reservation.guest_email,
        ),
        source=reservation.source,
        created_at=reservation.payload_created_at,
    )


@router.post(
    "",
    response_model=schemas.ReservationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_reservation(
    payload: schemas.ReservationCreate,
    db: Session = Depends(get_db),
    correlation_id: str | None = Header(default=None, alias="X-Correlation-Id"),
) -> schemas.ReservationResponse:
    """
    Creates a new reservation:
    - checks if reservation_id is unique
    - saves to DB
    - publishes event to Kafka
    """

    # Generate correlation_id if not provided
    received_correlation_id = correlation_id or str(uuid.uuid4())

    # Better to initialize logger before the try-except block, so it is always created
    # Bind correlation_id and reservation_id to the logger
    request_logger = logger.bind(
        correlation_id=received_correlation_id,
        reservation_id=payload.reservation_id,
    )
    request_logger.info(
        "reservation_request_received",
        room=payload.room,
        source=payload.source,
    )

    try:
        # Duplicate check
        existing = repository.get_reservation_by_reservation_id(
            db=db,
            reservation_id=payload.reservation_id,
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Reservation with this reservation_id already exists",
            )

        # Create ORM-object Reservation
        reservation = models.Reservation(
            reservation_id=payload.reservation_id,
            room=payload.room,
            start_time=payload.start_time,
            end_time=payload.end_time,
            guest_first_name=payload.guest.first_name,
            guest_last_name=payload.guest.last_name,
            guest_email=payload.guest.email,
            source=payload.source,
            payload_created_at=payload.created_at,
        )

        # Save to DB
        repository.create_reservation(db, reservation)
        db.commit()

        request_logger.info("reservation_persisted_to_db")

        # Publish event to Kafka
        send_reservation_created_event(payload, correlation_id=received_correlation_id)

        request_logger.info("reservation_event_published_to_kafka")

        # Response to client
        return schemas.ReservationResponse(
            reservation_id=payload.reservation_id,
            status="ok",
        )

    except SQLAlchemyError:
        db.rollback()
        request_logger.exception("database_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error"
        )
    except KafkaError:
        request_logger.exception("kafka_publish_error")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to publish event to Kafka"
        )
