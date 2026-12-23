import asyncio
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from src.models import PurchaseConfirmation, Ticket, TicketStatus
from tests.conftest import requires_postgres

EVENT = {
    "name": "Concierto",
    "date": "2999-05-01T20:00:00-05:00",
    "location": "Bogotá",
    "total_tickets": 3,
    "ticket_price": 50_000,
}


async def test_create_event_and_list_its_tickets(client, admin):
    _, headers = admin
    response = await client.post("/events/create", headers=headers, json=EVENT)
    assert response.status_code == 201
    event_id = response.json()["id"]

    events = (await client.get("/events/")).json()
    assert [event["id"] for event in events] == [event_id]
    assert events[0]["date"] == "2999-05-02T01:00:00Z"

    tickets = (await client.get(f"/events/{event_id}/tickets")).json()
    assert [ticket["seat_number"] for ticket in tickets] == ["Seat-1", "Seat-2", "Seat-3"]
    assert (await client.get("/events/999/tickets")).status_code == 404


@pytest.mark.parametrize(
    "change",
    [
        {"ticket_price": -1},
        {"total_tickets": 0},
        {"total_tickets": 10_001},
        {"date": "2999-05-01T20:00:00"},
        {"name": ""},
    ],
)
async def test_create_event_rejects_invalid_data(client, admin, change):
    _, headers = admin
    response = await client.post("/events/create", headers=headers, json=EVENT | change)
    assert response.status_code == 422


async def test_buy_ticket(client, db, buyer, ticket):
    user, headers = buyer
    response = await client.post(f"/tickets/buy/{ticket.id}", headers=headers)
    assert response.status_code == 200
    assert response.json() == {"status": "success", "ticket": ticket.id}

    own_tickets = (await client.get("/tickets/me", headers=headers)).json()
    assert [own["id"] for own in own_tickets] == [ticket.id]
    assert own_tickets[0]["event"]["name"] == "Concierto"

    available = await client.get(
        f"/events/{ticket.event_id}/tickets", params={"status": "available"}
    )
    assert available.json() == []

    confirmation = await db.scalar(select(PurchaseConfirmation))
    assert (confirmation.ticket_id, confirmation.user_id) == (ticket.id, user.id)


async def test_ticket_cannot_be_bought_twice(client, buyer, make_user, ticket):
    _, headers = buyer
    _, other_headers = await make_user("luis@example.com")

    assert (await client.post(f"/tickets/buy/{ticket.id}", headers=headers)).status_code == 200
    for retry_headers in (headers, other_headers):
        response = await client.post(f"/tickets/buy/{ticket.id}", headers=retry_headers)
        assert response.status_code == 400
    assert (await client.get("/tickets/me", headers=other_headers)).json() == []


async def test_past_events_are_neither_listed_nor_sold(client, buyer, make_ticket):
    _, headers = buyer
    ticket = await make_ticket(starts_in=timedelta(hours=-1))

    assert (await client.get("/events/")).json() == []
    response = await client.post(f"/tickets/buy/{ticket.id}", headers=headers)
    assert response.status_code == 400


async def test_buy_unknown_ticket(client, buyer):
    _, headers = buyer
    assert (await client.post("/tickets/buy/999", headers=headers)).status_code == 404


async def test_released_ticket_can_be_sold_again(client, admin, buyer, make_user, ticket):
    _, admin_headers = admin
    _, headers = buyer
    _, other_headers = await make_user("luis@example.com")
    release_url = f"/admin/tickets/{ticket.id}/release"
    await client.post(f"/tickets/buy/{ticket.id}", headers=headers)

    response = await client.post(release_url, headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "available"
    assert (await client.post(release_url, headers=admin_headers)).status_code == 400

    response = await client.post(f"/tickets/buy/{ticket.id}", headers=other_headers)
    assert response.status_code == 200
    assert (await client.get("/tickets/me", headers=headers)).json() == []


@requires_postgres
async def test_concurrent_purchases_sell_the_ticket_once(client, db, make_user, ticket):
    buyers = [await make_user(f"comprador{n}@example.com") for n in range(10)]

    responses = await asyncio.gather(
        *(client.post(f"/tickets/buy/{ticket.id}", headers=headers) for _, headers in buyers)
    )

    codes = [response.status_code for response in responses]
    assert sorted(codes) == [200] + [400] * 9
    winner, _ = buyers[codes.index(200)]
    sold = await db.scalar(select(Ticket).execution_options(populate_existing=True))
    assert (sold.status, sold.owner_id) == (TicketStatus.SOLD, winner.id)
    assert await db.scalar(select(func.count(PurchaseConfirmation.id))) == 1
