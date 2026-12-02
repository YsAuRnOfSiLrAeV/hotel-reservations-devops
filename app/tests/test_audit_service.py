from app.audit_service.consumer import process_message
from app.audit_service.models import ReservationAudit


def test_process_message_creates_audit_entry(db_session):
    message = {
        "reservation_id": "res-123",
        "event_type": "reservation_created",
        "room": "101",
        "source": "web",
        "correlation_id": "corr-123",
    }

    # Key can be None, because reservation_id is in the message
    process_message(db_session, message, key=None)

    audit_rows = db_session.query(ReservationAudit).all()
    assert len(audit_rows) == 1

    row = audit_rows[0]
    assert row.reservation_id == "res-123"
    assert row.event_type == "reservation_created"
    assert row.status == "success"
    assert row.correlation_id == "corr-123"
    # Payload should contain the original message
    assert row.payload["room"] == "101"
    assert row.payload["source"] == "web"
