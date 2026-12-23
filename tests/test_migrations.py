import asyncio

from alembic import command
from sqlalchemy import text

from src.database import engine


async def test_upgrade_keeps_the_data_of_an_existing_database(alembic_config):
    """Parte de una base creada sin Alembic, como la que dejaba `create_all`."""
    await engine.dispose()
    await asyncio.to_thread(command.downgrade, alembic_config, "base")
    await asyncio.to_thread(command.upgrade, alembic_config, "0001")
    async with engine.begin() as connection:
        await connection.execute(text("DROP TABLE alembic_version"))
        await connection.execute(
            text(
                "INSERT INTO users (id, email, hashed_password, is_active, role) "
                "VALUES (1, 'ana@example.com', 'hash', true, 'USER')"
            )
        )
        await connection.execute(
            text(
                "INSERT INTO events (id, name, date, location) "
                "VALUES (1, 'Concierto', '2030-01-01 20:00:00', 'Bogotá')"
            )
        )
        await connection.execute(
            text(
                "INSERT INTO tickets (id, event_id, seat_number, price, status, owner_id) "
                "VALUES (1, 1, 'Seat-1', 100, 'SOLD', 1)"
            )
        )
    await engine.dispose()

    await asyncio.to_thread(command.upgrade, alembic_config, "head")
    await asyncio.to_thread(command.check, alembic_config)

    async with engine.connect() as connection:
        rows = await connection.execute(text("SELECT seat_number, status, owner_id FROM tickets"))
        assert [tuple(row) for row in rows] == [("Seat-1", "SOLD", 1)]
