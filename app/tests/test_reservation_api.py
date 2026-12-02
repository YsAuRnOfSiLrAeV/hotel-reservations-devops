from datetime import datetime, timezone


def _build_payload(reservation_id: str = "res-1") -> dict:
    """Helper constructor for a valid payload."""
    now = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    return {
        "reservation_id": reservation_id,
        "room": "101",
        "start_time": now.isoformat(),
        "end_time": now.isoformat(),
        "guest": {
            "first_name": "Name",
            "last_name": "Surname",
            "email": "user@example.com",
        },
        "source": "web",
        "created_at": now.isoformat(),
    }


def test_create_reservation_success(client):
    payload = _build_payload("res-success-1")

    response = client.post("/reservations", json=payload)

    assert response.status_code == 201
    data = response.json()
    assert data["reservation_id"] == "res-success-1"
    assert data["status"] == "ok"


def test_create_reservation_conflict_same_id(client):
    payload = _build_payload("res-dup-1")

    # First request - creation
    first = client.post("/reservations", json=payload)
    assert first.status_code == 201

    # Second request with the same reservation_id - should return 409
    second = client.post("/reservations", json=payload)
    assert second.status_code == 409
    assert second.json()["detail"] == "Reservation with this reservation_id already exists"


def test_create_reservation_invalid_email_returns_422(client):
    payload = _build_payload("res-bad-email")
    payload["guest"]["email"] = "not-an-email"

    response = client.post("/reservations", json=payload)

    assert response.status_code == 422
