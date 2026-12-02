from fastapi import FastAPI

from app.reservation_service.api import router as reservations_router

app = FastAPI(title="Reservation Middleware")

app.include_router(reservations_router)

@app.get("/health")
def health_check():
    return {"status": "ok"}
