from datetime import UTC, datetime, timedelta
from uuid import uuid4

import bcrypt
import jwt
from fastapi.concurrency import run_in_threadpool

from src.config import settings
from src.models.user import User
from src.schemas.auth import Token

ALGORITHM = "HS256"
ACCESS_TOKEN_LIFETIME = timedelta(minutes=30)
REFRESH_TOKEN_LIFETIME = timedelta(days=7)

# bcrypt solo tiene en cuenta los primeros 72 bytes y rechaza entradas más largas.
BCRYPT_MAX_BYTES = 72


# bcrypt es lento a propósito: en el event loop detendría el resto de peticiones.
async def hash_password(password: str) -> str:
    hashed = await run_in_threadpool(bcrypt.hashpw, password.encode(), bcrypt.gensalt())
    return hashed.decode()


async def verify_password(password: str, hashed_password: str) -> bool:
    candidate = password.encode()[:BCRYPT_MAX_BYTES]
    return await run_in_threadpool(bcrypt.checkpw, candidate, hashed_password.encode())


def _create_token(user: User, token_type: str, lifetime: timedelta) -> str:
    payload = {
        "sub": user.email,
        "sid": user.active_session_id,
        "type": token_type,
        "exp": datetime.now(UTC) + lifetime,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def create_access_token(user: User) -> str:
    return _create_token(user, "access", ACCESS_TOKEN_LIFETIME)


def start_session(user: User) -> Token:
    """Abre una sesión nueva, lo que invalida los tokens de la anterior."""
    user.active_session_id = uuid4().hex
    return Token(
        access_token=create_access_token(user),
        refresh_token=_create_token(user, "refresh", REFRESH_TOKEN_LIFETIME),
    )


def decode_token(token: str, token_type: str) -> dict | None:
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITHM],
            options={"require": ["exp", "sub", "sid"]},
        )
    except jwt.InvalidTokenError:
        return None
    return payload if payload.get("type") == token_type else None
