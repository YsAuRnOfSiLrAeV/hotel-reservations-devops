from sqlalchemy.orm import Session

from app.audit_service.models import ReservationAudit


def create_audit_entry(
    db: Session,
    audit: ReservationAudit,
) -> None:
    """
    Adds audit entry to the session.
    Here we don't commit, so the calling code decides when to commit.
    """
    db.add(audit)
