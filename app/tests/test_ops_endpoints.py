from sqlalchemy.exc import OperationalError

from app.common.db import get_db
from app.reservation_service.main import app
from app.tests.test_reservation_api import _build_payload


def test_get_reservation_returns_saved_reservation(client):
    payload = _build_payload("res-get-1")
    assert client.post("/reservations", json=payload).status_code == 201

    response = client.get("/reservations/res-get-1")

    assert response.status_code == 200
    data = response.json()
    assert data["reservation_id"] == "res-get-1"
    assert data["room"] == "101"
    assert data["guest"]["email"] == "user@example.com"


def test_get_unknown_reservation_returns_404(client):
    response = client.get("/reservations/does-not-exist")

    assert response.status_code == 404


def test_health_has_no_dependencies(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ready_when_database_answers(client):
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_ready_returns_503_when_database_fails(client):
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("db down"))

    app.dependency_overrides[get_db] = lambda: BrokenSession()

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["database"] == "down"
