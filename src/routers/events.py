from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from src.dependencies import CurrentAdmin, DbSession, EntityId, Limit, Skip
from src.models import Event, Ticket, TicketStatus
from src.schemas.event import EventCreate, EventResponse
from src.schemas.ticket import TicketResponse
from src.services.event_service import create_event_with_tickets

router = APIRouter()


@router.post("/create", status_code=status.HTTP_201_CREATED)
async def create_event(event_in: EventCreate, _: CurrentAdmin, db: DbSession):
    event = await create_event_with_tickets(event_in, db)
    return {
        "msg": "Evento creado por Administrador",
        "id": event.id,
        "total_tickets": event_in.total_tickets,
    }


@router.get("/", response_model=list[EventResponse])
async def list_upcoming_events(db: DbSession, skip: Skip = 0, limit: Limit = 20):
    events = await db.scalars(
        select(Event)
        .where(Event.date > datetime.now(UTC))
        .order_by(Event.date, Event.id)
        .offset(skip)
        .limit(limit)
    )
    return events.all()


@router.get("/{event_id}/tickets", response_model=list[TicketResponse])
async def list_event_tickets(
    event_id: EntityId,
    db: DbSession,
    ticket_status: Annotated[TicketStatus | None, Query(alias="status")] = None,
    skip: Skip = 0,
    limit: Limit = 50,
):
    if await db.get(Event, event_id) is None:
        raise HTTPException(status_code=404, detail="Evento no encontrado")

    query = select(Ticket).where(Ticket.event_id == event_id).order_by(Ticket.id)
    if ticket_status is not None:
        query = query.where(Ticket.status == ticket_status)
    tickets = await db.scalars(query.offset(skip).limit(limit))
    return tickets.all()
