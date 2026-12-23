import json

from aio_pika import DeliveryMode, Message
from aio_pika.abc import AbstractChannel, AbstractQueue

QUEUE = "ticket_confirmations"
FAILED_QUEUE = "ticket_confirmations.failed"


async def declare_queue(channel: AbstractChannel) -> AbstractQueue:
    """Declara la cola de confirmaciones; los mensajes rechazados pasan a FAILED_QUEUE."""
    await channel.declare_queue(FAILED_QUEUE, durable=True)
    return await channel.declare_queue(
        QUEUE,
        durable=True,
        arguments={
            "x-dead-letter-exchange": "",
            "x-dead-letter-routing-key": FAILED_QUEUE,
        },
    )


async def publish_confirmation(channel: AbstractChannel, confirmation_id: int) -> None:
    await channel.default_exchange.publish(
        Message(
            json.dumps({"confirmation_id": confirmation_id}).encode(),
            content_type="application/json",
            delivery_mode=DeliveryMode.PERSISTENT,
        ),
        routing_key=QUEUE,
    )
