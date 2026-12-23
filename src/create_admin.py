"""Crea un administrador o asciende a un usuario existente.

Uso: python -m src.create_admin correo@ejemplo.com
"""

import argparse
import asyncio
from getpass import getpass

from pydantic import ValidationError, validate_email
from sqlalchemy import select

from src.database import AsyncSessionLocal, engine
from src.models import User, UserRole
from src.schemas.user import UserCreate
from src.security import hash_password


def email_address(value: str) -> str:
    return validate_email(value)[1]


async def promote(email: str) -> bool:
    async with AsyncSessionLocal() as db:
        user = await db.scalar(select(User).where(User.email == email))
        if user is None:
            return False
        user.role = UserRole.ADMIN
        await db.commit()
        return True


async def create_admin(email: str, password: str) -> None:
    data = UserCreate(email=email, password=password)
    async with AsyncSessionLocal() as db:
        db.add(
            User(
                email=data.email,
                hashed_password=await hash_password(data.password),
                role=UserRole.ADMIN,
            )
        )
        await db.commit()


async def main() -> None:
    parser = argparse.ArgumentParser(description="Crea o asciende a un administrador")
    parser.add_argument("email", type=email_address)
    email = parser.parse_args().email

    try:
        if await promote(email):
            print(f"{email} ahora es administrador")
            return
        await create_admin(email, getpass("Contraseña: "))
        print(f"Administrador {email} creado")
    except ValidationError as error:
        raise SystemExit("; ".join(e["msg"] for e in error.errors())) from None
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
