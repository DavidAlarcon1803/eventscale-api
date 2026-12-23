import os
import secrets
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic.config import Config
from httpx import ASGITransport, AsyncClient

# La configuración se lee al importar `src`, así que hay que fijarla antes.
sqlite_file = Path(tempfile.mkdtemp()) / "test.db"
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL", f"sqlite+aiosqlite:///{sqlite_file.as_posix()}"
)
os.environ["RABBITMQ_URL"] = os.getenv("TEST_RABBITMQ_URL", "")
os.environ["SECRET_KEY"] = secrets.token_hex(32)

from alembic import command

from src.database import AsyncSessionLocal, Base, engine
from src.main import app
from src.models import Event, Ticket, User, UserRole
from src.routers.auth import login_limiter, register_limiter
from src.security import hash_password, start_session

PASSWORD = "una-clave-larga"

requires_postgres = pytest.mark.skipif(
    engine.dialect.name != "postgresql",
    reason="necesita PostgreSQL: SQLite ignora SELECT ... FOR UPDATE",
)


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(Path(__file__).parent.parent / "alembic.ini")


@pytest.fixture(scope="session", autouse=True)
def database(alembic_config):
    command.upgrade(alembic_config, "head")


@pytest.fixture(autouse=True)
async def clean_state(database):
    yield
    async with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            await connection.execute(table.delete())
    login_limiter.hits.clear()
    register_limiter.hits.clear()


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def db():
    async with AsyncSessionLocal() as session:
        yield session


@pytest.fixture(scope="session")
async def password_hash() -> str:
    return await hash_password(PASSWORD)


@pytest.fixture
def make_user(db, password_hash):
    """Crea un usuario con la sesión iniciada y devuelve sus cabeceras de autenticación."""

    async def make(email: str, role: UserRole = UserRole.USER) -> tuple[User, dict[str, str]]:
        user = User(email=email, hashed_password=password_hash, role=role)
        db.add(user)
        tokens = start_session(user)
        await db.commit()
        return user, {"Authorization": f"Bearer {tokens.access_token}"}

    return make


@pytest.fixture
async def admin(make_user):
    return await make_user("admin@example.com", UserRole.ADMIN)


@pytest.fixture
async def buyer(make_user):
    return await make_user("ana@example.com")


@pytest.fixture
def make_ticket(db):
    async def make(starts_in: timedelta = timedelta(days=30)) -> Ticket:
        event = Event(name="Concierto", location="Bogotá", date=datetime.now(UTC) + starts_in)
        ticket = Ticket(event=event, seat_number="Seat-1", price=50_000)
        db.add(ticket)
        await db.commit()
        return ticket

    return make


@pytest.fixture
async def ticket(make_ticket):
    return await make_ticket()
