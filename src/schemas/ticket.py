from pydantic import BaseModel, ConfigDict

from src.models.ticket import TicketStatus
from src.schemas.event import EventResponse


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    seat_number: str
    price: int
    status: TicketStatus


class OwnedTicketResponse(TicketResponse):
    event: EventResponse
