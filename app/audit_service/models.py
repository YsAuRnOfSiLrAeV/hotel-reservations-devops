from datetime import datetime
from typing import Any, Dict

from sqlalchemy import JSON, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.common.db import Base


class ReservationAudit(Base):
    __tablename__ = "reservation_audit"

    # Technical primary key for this audit table - auto-incrementing id for ordering and joins
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    reservation_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    event_type: Mapped[str] = mapped_column(String(100), nullable=False)

    status: Mapped[str] = mapped_column(String(50), nullable=False)

    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)

    # Error message if status = "error", otherwise can be None
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    correlation_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)

    # Time when the event was written to DB
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
