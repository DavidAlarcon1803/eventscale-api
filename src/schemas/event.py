from datetime import datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class EventCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    date: AwareDatetime = Field(description="Fecha ISO 8601 con zona horaria")
    location: str = Field(min_length=1, max_length=200)
    total_tickets: int = Field(ge=1, le=10_000)
    ticket_price: int = Field(ge=0, le=2**31 - 1)


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    date: datetime
    location: str
