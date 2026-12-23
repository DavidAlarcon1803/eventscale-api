from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from src.dependencies import CurrentUser, DbSession, EntityId, Limit, Skip
from src.models import Ticket
from src.schemas.ticket import OwnedTicketResponse
from src.services import ticket_service
from src.services.confirmation_service import notify_purchase

router = APIRouter()


@router.post("/buy/{ticket_id}")
async def buy_ticket(ticket_id: EntityId, current_user: CurrentUser, db: DbSession):
    ticket = await ticket_service.buy_ticket(ticket_id, current_user.id, db)
    notify_purchase()
    return {"status": "success", "ticket": ticket.id}


@router.get("/me", response_model=list[OwnedTicketResponse])
async def list_own_tickets(
    current_user: CurrentUser, db: DbSession, skip: Skip = 0, limit: Limit = 50
):
    tickets = await db.scalars(
        select(Ticket)
        .where(Ticket.owner_id == current_user.id)
        .options(joinedload(Ticket.event))
        .order_by(Ticket.id)
        .offset(skip)
        .limit(limit)
    )
    return tickets.all()
