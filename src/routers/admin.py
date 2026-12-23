from fastapi import APIRouter

from src.dependencies import CurrentAdmin, DbSession, EntityId
from src.services import ticket_service

router = APIRouter()


@router.post("/tickets/{ticket_id}/release")
async def release_ticket(ticket_id: EntityId, admin: CurrentAdmin, db: DbSession):
    """Cancela una compra y vuelve a poner el asiento a la venta."""
    ticket = await ticket_service.release_ticket(ticket_id, db)
    return {
        "msg": f"Ticket {ticket.id} liberado exitosamente por admin {admin.email}",
        "status": ticket.status,
        "seat": ticket.seat_number,
    }
