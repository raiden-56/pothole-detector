from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORM


def _strong(pw: str) -> str:
    if len(pw) < 8:
        raise ValueError("Password must be at least 8 characters")
    if not any(c.isdigit() for c in pw) or not any(c.isalpha() for c in pw):
        raise ValueError("Password must contain letters and numbers")
    return pw


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=32)

    _pw = field_validator("password")(_strong)


class LoginIn(BaseModel):
    # Not EmailStr: login must work for any stored address (e.g. seeded *.local accounts)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(max_length=128)

    _pw = field_validator("new_password")(_strong)


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    phone: str | None
    role: str
    permissions: list[str]
    department_id: int | None
    city_id: int | None
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None

    @classmethod
    def from_user(cls, u) -> "UserOut":
        return cls(id=u.id, email=u.email, full_name=u.full_name, phone=u.phone, role=u.role.name,
                   permissions=sorted(u.role.permission_codes), department_id=u.department_id, city_id=u.city_id,
                   is_active=u.is_active, created_at=u.created_at, last_login_at=u.last_login_at)


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class UserCreateIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = None
    role: str
    department_id: int | None = None
    city_id: int | None = None

    _pw = field_validator("password")(_strong)


class UserUpdateIn(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = None
    role: str | None = None
    department_id: int | None = None
    city_id: int | None = None
    is_active: bool | None = None
