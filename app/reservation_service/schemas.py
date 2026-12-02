from datetime import datetime

from pydantic import BaseModel, EmailStr


class Guest(BaseModel):
    first_name: str
    last_name: str | None = None
    email: EmailStr


class ReservationCreate(BaseModel):
    reservation_id: str
    room: str
    start_time: datetime
    end_time: datetime
    guest: Guest
    source: str
    created_at: datetime


class ReservationResponse(BaseModel):
    reservation_id: str
    status: str


class ReservationDetails(BaseModel):
    reservation_id: str
    room: str
    start_time: datetime
    end_time: datetime
    guest: Guest
    source: str
    created_at: datetime
