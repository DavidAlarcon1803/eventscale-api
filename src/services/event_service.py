from sqlalchemy import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Event, Ticket
from src.schemas.event import EventCreate


async def create_event_with_tickets(event_in: EventCreate, db: AsyncSession) -> Event:
    event = Event(name=event_in.name, date=event_in.date, location=event_in.location)
    db.add(event)
    await db.flush()

    await db.execute(
        insert(Ticket),
        [
            {
                "event_id": event.id,
                "seat_number": f"Seat-{number}",
                "price": event_in.ticket_price,
            }
            for number in range(1, event_in.total_tickets + 1)
        ],
    )
    await db.commit()
    return event
