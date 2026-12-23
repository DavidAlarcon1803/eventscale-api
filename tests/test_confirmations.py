import json
from unittest.mock import AsyncMock

import aio_pika
import pytest
from sqlalchemy import select

from src import worker
from src.config import settings
from src.models import PurchaseConfirmation, Ticket
from src.rabbitmq_client import FAILED_QUEUE, declare_queue
from src.services import confirmation_service


@pytest.fixture
async def confirmation(db, buyer, ticket):
    user, _ = buyer
    ticket.owner_id = user.id
    confirmation = PurchaseConfirmation(ticket_id=ticket.id, user_id=user.id)
    db.add(confirmation)
    await db.commit()
    return confirmation


@pytest.fixture(autouse=True)
def no_retry_delay(monkeypatch):
    monkeypatch.setattr(worker, "RETRY_DELAY_SECONDS", 0)


def message_for(confirmation_id: int) -> AsyncMock:
    return AsyncMock(body=json.dumps({"confirmation_id": confirmation_id}).encode())


async def test_confirmation_stays_pending_if_rabbitmq_fails(monkeypatch, db, confirmation):
    monkeypatch.setattr(aio_pika, "connect", AsyncMock(side_effect=ConnectionError))

    with pytest.raises(ConnectionError):
        await confirmation_service.publish_pending()

    await db.refresh(confirmation)
    assert confirmation.published_at is None


async def test_repeated_message_is_processed_once(caplog, db, confirmation):
    caplog.set_level("INFO")
    for _ in range(2):
        message = message_for(confirmation.id)
        await worker.handle_message(message)
        message.ack.assert_awaited_once()

    await db.refresh(confirmation)
    assert confirmation.sent_at is not None
    assert caplog.text.count("[Simulado]") == 1


async def test_cancelled_purchase_is_not_confirmed(caplog, db, confirmation):
    caplog.set_level("INFO")
    message = message_for(confirmation.id)
    ticket = await db.get(Ticket, confirmation.ticket_id)
    ticket.owner_id = None
    await db.commit()

    await worker.handle_message(message)

    message.ack.assert_awaited_once()
    assert "[Simulado]" not in caplog.text


async def test_temporary_failure_is_retried(monkeypatch):
    send = AsyncMock(side_effect=[ConnectionError, None])
    monkeypatch.setattr(worker, "send_confirmation", send)
    message = message_for(1)

    await worker.handle_message(message)

    assert send.await_count == 2
    message.ack.assert_awaited_once()


@pytest.mark.parametrize("body", [b"no es json", b'{"confirmation_id": 999}'])
async def test_message_is_rejected_after_the_last_attempt(body):
    message = AsyncMock(body=body)

    await worker.handle_message(message)

    message.ack.assert_not_awaited()
    message.reject.assert_awaited_once_with(requeue=False)


@pytest.mark.skipif(not settings.rabbitmq_url, reason="necesita RabbitMQ")
async def test_round_trip_through_rabbitmq(db, confirmation):
    connection = await aio_pika.connect(settings.rabbitmq_url)
    async with connection:
        channel = await connection.channel()
        queue = await declare_queue(channel)
        failed_queue = await channel.declare_queue(FAILED_QUEUE, durable=True)
        await queue.purge()
        await failed_queue.purge()

        await confirmation_service.publish_pending()
        await worker.handle_message(await queue.get(timeout=5))
        await db.refresh(confirmation)
        assert confirmation.published_at is not None
        assert confirmation.sent_at is not None

        await channel.default_exchange.publish(aio_pika.Message(b"no es json"), queue.name)
        await worker.handle_message(await queue.get(timeout=5))
        async with failed_queue.iterator(timeout=5) as failed_messages:
            failed = await anext(failed_messages)
            assert failed.body == b"no es json"
            await failed.ack()

    assert (await db.scalars(select(PurchaseConfirmation.id))).all() == [confirmation.id]
