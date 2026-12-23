import asyncio
import logging
from contextlib import suppress
from datetime import UTC, datetime

import aio_pika
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from src.config import settings
from src.database import AsyncSessionLocal
from src.models import PurchaseConfirmation, Ticket
from src.rabbitmq_client import declare_queue, publish_confirmation

logger = logging.getLogger(__name__)

RETRY_SECONDS = 60

_new_purchase = asyncio.Event()


def notify_purchase() -> None:
    _new_purchase.set()


async def publish_pending() -> None:
    """Publica en RabbitMQ las confirmaciones que aún no han salido de la base de datos.

    Si algo falla a mitad, se vuelven a publicar todas las del lote. El worker descarta las
    que ya haya procesado.
    """
    async with AsyncSessionLocal() as db:
        result = await db.scalars(
            select(PurchaseConfirmation)
            .where(PurchaseConfirmation.published_at.is_(None))
            .order_by(PurchaseConfirmation.id)
            .with_for_update(skip_locked=True)
        )
        pending = result.all()
        if not pending:
            return

        connection = await aio_pika.connect(settings.rabbitmq_url, timeout=10)
        async with connection:
            channel = await connection.channel()
            await declare_queue(channel)
            for confirmation in pending:
                await publish_confirmation(channel, confirmation.id)
                confirmation.published_at = datetime.now(UTC)
        await db.commit()


async def run_publisher() -> None:
    """Publica al arrancar y tras cada compra; si falla, reintenta cada RETRY_SECONDS.

    Sin fallos pendientes no consulta la base de datos, para que Neon pueda suspenderla.
    """
    if not settings.rabbitmq_url:
        logger.warning("RABBITMQ_URL no está definida: las confirmaciones quedarán pendientes")
        return

    while True:
        _new_purchase.clear()
        retry_in = None
        try:
            await publish_pending()
        except Exception as error:
            logger.warning("Confirmaciones sin publicar, se reintentará: %r", error)
            retry_in = RETRY_SECONDS
        with suppress(TimeoutError):
            await asyncio.wait_for(_new_purchase.wait(), retry_in)


async def send_confirmation(confirmation_id: int) -> None:
    async with AsyncSessionLocal() as db:
        confirmation = await db.scalar(
            select(PurchaseConfirmation)
            .where(PurchaseConfirmation.id == confirmation_id)
            .options(joinedload(PurchaseConfirmation.ticket).joinedload(Ticket.event))
            .with_for_update(of=PurchaseConfirmation)
        )
        if confirmation is None:
            raise LookupError(f"No existe la confirmación {confirmation_id}")
        if confirmation.sent_at is not None:
            logger.info("La confirmación %s ya estaba enviada", confirmation_id)
            return
        if confirmation.ticket.owner_id != confirmation.user_id:
            logger.info("Confirmación %s descartada: la compra se anuló", confirmation_id)
            return

        # Aquí iría la llamada al proveedor de correo; de momento solo queda registrada.
        logger.info(
            "[Simulado] Correo al usuario %s: asiento %s para %s",
            confirmation.user_id,
            confirmation.ticket.seat_number,
            confirmation.ticket.event.name,
        )
        confirmation.sent_at = datetime.now(UTC)
        await db.commit()
