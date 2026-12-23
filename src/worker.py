import asyncio
import json
import logging

import aio_pika
from aio_pika.abc import AbstractIncomingMessage

from src.config import settings
from src.rabbitmq_client import FAILED_QUEUE, declare_queue
from src.services.confirmation_service import send_confirmation

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 2


async def handle_message(message: AbstractIncomingMessage) -> None:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            await send_confirmation(json.loads(message.body)["confirmation_id"])
        except Exception:
            logger.exception("Intento %s de %s fallido", attempt, MAX_ATTEMPTS)
            if attempt < MAX_ATTEMPTS:
                await asyncio.sleep(RETRY_DELAY_SECONDS * attempt)
        else:
            await message.ack()
            return

    logger.error("Mensaje enviado a %s", FAILED_QUEUE)
    await message.reject(requeue=False)


async def main() -> None:
    if not settings.rabbitmq_url:
        raise RuntimeError("El worker necesita RABBITMQ_URL")

    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=10)
        queue = await declare_queue(channel)
        await queue.consume(handle_message)
        logger.info("Worker a la espera de mensajes")
        await asyncio.Future()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(main())
