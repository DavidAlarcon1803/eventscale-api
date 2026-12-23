from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import or_, select

from src.dependencies import CurrentAdmin, CurrentUser, DbSession, EntityId, Limit, Skip
from src.models import User
from src.schemas.auth import PasswordChanged
from src.schemas.user import (
    UserAdminUpdate,
    UserChangePassword,
    UserResponse,
    UserUpdateProfile,
)
from src.security import hash_password, start_session, verify_password

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def read_own_profile(current_user: CurrentUser):
    return current_user


@router.patch("/me", response_model=UserResponse)
async def update_own_profile(profile: UserUpdateProfile, current_user: CurrentUser, db: DbSession):
    for field, value in profile.model_dump(exclude_none=True).items():
        setattr(current_user, field, value)

    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.post("/me/change-password")
async def change_password(
    passwords: UserChangePassword, current_user: CurrentUser, db: DbSession
) -> PasswordChanged:
    """Cambia la contraseña y cierra la sesión anterior. Devuelve tokens nuevos."""
    if not await verify_password(passwords.old_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Contraseña actual incorrecta")
    if passwords.old_password == passwords.new_password:
        raise HTTPException(status_code=400, detail="La nueva contraseña debe ser diferente")

    current_user.hashed_password = await hash_password(passwords.new_password)
    tokens = start_session(current_user)
    await db.commit()
    return PasswordChanged(msg="Contraseña actualizada exitosamente", **tokens.model_dump())


@router.get("/", response_model=list[UserResponse])
async def list_users(
    _: CurrentAdmin,
    db: DbSession,
    skip: Skip = 0,
    limit: Limit = 20,
    search: Annotated[str | None, Query(min_length=3)] = None,
):
    query = select(User).order_by(User.created_at.desc(), User.id.desc())
    if search:
        query = query.where(
            or_(
                User.email.icontains(search, autoescape=True),
                User.full_name.icontains(search, autoescape=True),
            )
        )
    users = await db.scalars(query.offset(skip).limit(limit))
    return users.all()


@router.patch("/{user_id}/admin-update", response_model=UserResponse)
async def admin_update_user(
    user_id: EntityId, changes: UserAdminUpdate, current_admin: CurrentAdmin, db: DbSession
):
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    if user.id == current_admin.id:
        if changes.role is not None:
            raise HTTPException(status_code=400, detail="No puedes cambiar tu propio rol")
        if changes.is_active is False:
            raise HTTPException(status_code=400, detail="No puedes desactivar tu propia cuenta")

    if changes.role is not None:
        user.role = changes.role
    if changes.is_active is not None:
        user.is_active = changes.is_active
        if not changes.is_active:
            user.active_session_id = None

    await db.commit()
    await db.refresh(user)
    return user
