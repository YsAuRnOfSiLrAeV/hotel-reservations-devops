from typing import Optional

from sqlalchemy.orm import Session

from app.reservation_service.models import Reservation


def get_reservation_by_reservation_id(
    db: Session,
    reservation_id: str,
) -> Optional[Reservation]:
    """
    Returns reservation by its reservation_id,
    or None if there is no such reservation.
    """
    return (
        db.query(Reservation)
        .filter(Reservation.reservation_id == reservation_id)
        .first()
    )


def create_reservation(
    db: Session,
    reservation: Reservation,
) -> None:
    """
    Adds reservation to the session.
    Here we don't commit, so the calling code decides when to commit.
    """
    db.add(reservation)
