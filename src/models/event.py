from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import relationship

from src.database import Base, UTCDateTime


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    date = Column(UTCDateTime, nullable=False)
    location = Column(String, nullable=False)

    tickets = relationship("Ticket", back_populates="event", cascade="all, delete-orphan")
