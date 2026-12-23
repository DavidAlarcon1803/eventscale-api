import enum

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from src.database import Base


class TicketStatus(enum.StrEnum):
    AVAILABLE = "available"
    LOCKED = "locked"
    SOLD = "sold"


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = (Index("uq_tickets_event_seat", "event_id", "seat_number", unique=True),)

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id"), nullable=False)
    seat_number = Column(String, nullable=False)
    price = Column(Integer, nullable=False)
    status = Column(Enum(TicketStatus), default=TicketStatus.AVAILABLE)
    owner_id = Column(Integer, ForeignKey("users.id"), index=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    event = relationship("Event", back_populates="tickets")
