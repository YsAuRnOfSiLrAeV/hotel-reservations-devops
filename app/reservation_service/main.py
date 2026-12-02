from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.common.db import get_db
from app.common.logging import logger
from app.reservation_service.api import router as reservations_router

app = FastAPI(title="Reservation Middleware")

app.include_router(reservations_router)


@app.get("/health")
def health_check():
    """Liveness: the process answers. No dependencies, so a DB outage never restarts pods."""
    return {"status": "ok"}


@app.get("/ready")
def readiness_check(db: Session = Depends(get_db)):
    """
    Readiness: the pod can serve requests only if the database answers.
    Kafka is not checked on purpose, so a broker outage does not remove
    every pod from the Service at the same time.
    """
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.warning("readiness_db_unavailable")
        return JSONResponse(status_code=503, content={"status": "unavailable", "database": "down"})
    return {"status": "ready"}
