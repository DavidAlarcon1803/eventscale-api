from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Event, PurchaseConfirmation, Ticket, TicketStatus


async def _get_ticket_for_update(ticket_id: int, db: AsyncSession) -> Ticket:
    # El bloqueo dura hasta el commit: quien llegue después espera y lee el estado ya cambiado.
    ticket = await db.scalar(select(Ticket).where(Ticket.id == ticket_id).with_for_update())
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket no encontrado")
    return ticket


async def buy_ticket(ticket_id: int, user_id: int, db: AsyncSession) -> Ticket:
    ticket = await _get_ticket_for_update(ticket_id, db)
    if ticket.status != TicketStatus.AVAILABLE:
        raise HTTPException(status_code=400, detail="El ticket ya no está disponible")

    event = await db.get_one(Event, ticket.event_id)
    if event.date <= datetime.now(UTC):
        raise HTTPException(status_code=400, detail="El evento ya ha tenido lugar")

    ticket.status = TicketStatus.SOLD
    ticket.owner_id = user_id
    db.add(PurchaseConfirmation(ticket_id=ticket.id, user_id=user_id))
    await db.commit()
    return ticket


async def release_ticket(ticket_id: int, db: AsyncSession) -> Ticket:
    ticket = await _get_ticket_for_update(ticket_id, db)
    if ticket.status != TicketStatus.SOLD:
        raise HTTPException(
            status_code=400, detail="El ticket no está vendido, no se puede liberar"
        )

    ticket.status = TicketStatus.AVAILABLE
    ticket.owner_id = None
    await db.commit()
    return ticket
