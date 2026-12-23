from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from src.dependencies import CurrentUser, DbSession, unauthorized
from src.models import User
from src.rate_limit import RateLimiter
from src.schemas.auth import RefreshTokenRequest, Token
from src.schemas.user import UserCreate
from src.security import (
    create_access_token,
    decode_token,
    hash_password,
    start_session,
    verify_password,
)

router = APIRouter()

login_limiter = RateLimiter(max_requests=10, window_seconds=60)
register_limiter = RateLimiter(max_requests=5, window_seconds=60)


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(register_limiter)],
)
async def register(user_in: UserCreate, db: DbSession):
    hashed_password = await hash_password(user_in.password)
    db.add(User(**user_in.model_dump(exclude={"password"}), hashed_password=hashed_password))
    try:
        await db.commit()
    except IntegrityError:
        raise HTTPException(status_code=400, detail="Email ya registrado") from None
    return {"msg": "Usuario creado exitosamente"}


@router.post("/token", dependencies=[Depends(login_limiter)])
async def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession) -> Token:
    user = await db.scalar(select(User).where(User.email == form.username))
    if user is None or not await verify_password(form.password, user.hashed_password):
        raise unauthorized("Usuario o contraseña incorrectos")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuario inactivo")

    tokens = start_session(user)
    await db.commit()
    return tokens


@router.post("/refresh")
async def refresh_session(body: RefreshTokenRequest, db: DbSession) -> Token:
    invalid_token = unauthorized("Refresh token expirado o inválido")
    payload = decode_token(body.refresh_token, "refresh")
    if payload is None:
        raise invalid_token

    user = await db.scalar(select(User).where(User.email == payload["sub"]))
    if user is None or not user.is_active or user.active_session_id != payload["sid"]:
        raise invalid_token
    return Token(access_token=create_access_token(user), refresh_token=body.refresh_token)


@router.post("/logout")
async def logout(current_user: CurrentUser, db: DbSession):
    current_user.active_session_id = None
    await db.commit()
    return {"msg": "Sesión cerrada. Token invalidado."}
