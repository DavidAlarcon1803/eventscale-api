from datetime import UTC

from sqlalchemy import DateTime
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.types import TypeDecorator

from src.config import settings

connect_args = {"ssl": "require"} if "neon.tech" in settings.database_url else {}

# Neon cierra las conexiones inactivas: hay que comprobarlas antes de usarlas y renovarlas.
engine = create_async_engine(
    settings.database_url,
    connect_args=connect_args,
    echo=settings.sql_echo,
    hide_parameters=True,
    pool_pre_ping=True,
    pool_recycle=300,
)

AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


class UTCDateTime(TypeDecorator):
    """Fecha con zona horaria sobre una columna sin zona, guardada siempre en UTC."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return value.astimezone(UTC).replace(tzinfo=None) if value else None

    def process_result_value(self, value, dialect):
        return value.replace(tzinfo=UTC) if value else None


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
