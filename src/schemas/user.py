from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from src.models.user import UserRole
from src.security import BCRYPT_MAX_BYTES


def _fits_in_bcrypt(password: str) -> str:
    if len(password.encode()) > BCRYPT_MAX_BYTES:
        raise ValueError(f"La contraseña no puede superar {BCRYPT_MAX_BYTES} bytes")
    return password


NewPassword = Annotated[str, Field(min_length=8), AfterValidator(_fits_in_bcrypt)]


class UserUpdateProfile(BaseModel):
    full_name: str | None = Field(default=None, max_length=120)
    phone_number: str | None = Field(default=None, max_length=30)


class UserCreate(UserUpdateProfile):
    email: EmailStr
    password: NewPassword


class UserChangePassword(BaseModel):
    old_password: str
    new_password: NewPassword


class UserAdminUpdate(BaseModel):
    role: UserRole | None = None
    is_active: bool | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str | None
    phone_number: str | None
    is_active: bool
    role: UserRole
    created_at: datetime
    updated_at: datetime
