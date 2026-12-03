import jwt
from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.constants import RoleName
from app.core.errors import AppError
from app.core.rate_limit import rate_limit
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.db.base import utcnow
from app.db.session import get_db
from app.models import Role, User
from app.schemas.auth import ChangePasswordIn, LoginIn, RefreshIn, RegisterIn, TokenOut, UserOut
from app.schemas.common import Message
from app.services.audit import audit

router = APIRouter(prefix="/auth", tags=["auth"])

login_limit = rate_limit("login", lambda: settings.login_per_minute, 60)
register_limit = rate_limit("register", lambda: settings.register_per_hour, 3600)


def _tokens(user: User) -> TokenOut:
    return TokenOut(access_token=create_access_token(user.id, user.role_name),
                    refresh_token=create_refresh_token(user.id), expires_in=settings.access_token_minutes * 60,
                    user=UserOut.from_user(user))


def _authenticate(db: Session, email: str, password: str, request: Request) -> User:
    user = db.scalars(select(User).where(func.lower(User.email) == email.lower())).first()
    if user is None or not verify_password(password, user.password_hash):
        audit(db, "auth.login_failed", "user", None, details={"email": email.lower()}, request=request)
        db.commit()
        raise AppError(401, "invalid_credentials", "Incorrect email or password")
    if not user.is_active:
        raise AppError(403, "account_disabled", "This account has been disabled")
    user.last_login_at = utcnow()
    audit(db, "auth.login", "user", user.id, actor=user, request=request)
    db.commit()
    return user


@router.post("/register", response_model=TokenOut, status_code=201, dependencies=[Depends(register_limit)])
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    if db.scalars(select(User).where(func.lower(User.email) == body.email.lower())).first():
        raise AppError(409, "email_taken", "An account with this email already exists")
    role = db.scalars(select(Role).where(Role.name == RoleName.CITIZEN)).one()
    user = User(email=body.email.lower(), full_name=body.full_name.strip(), phone=body.phone,
                password_hash=hash_password(body.password), role_id=role.id)
    db.add(user)
    db.flush()
    audit(db, "auth.register", "user", user.id, actor=user, request=request)
    db.commit()
    db.refresh(user)
    return _tokens(user)


@router.post("/login", response_model=TokenOut, dependencies=[Depends(login_limit)])
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    return _tokens(_authenticate(db, body.email, body.password, request))


@router.post("/token", response_model=TokenOut, dependencies=[Depends(login_limit)],
             summary="OAuth2 password flow (used by the Swagger 'Authorize' button)")
def token(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    return _tokens(_authenticate(db, form.username, form.password, request))


@router.post("/refresh", response_model=TokenOut)
def refresh(body: RefreshIn, db: Session = Depends(get_db)):
    try:
        payload = decode_token(body.refresh_token, "refresh")
    except jwt.PyJWTError as exc:
        raise AppError(401, "invalid_token", "Invalid or expired refresh token") from exc
    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise AppError(401, "invalid_token", "Account disabled or not found")
    return _tokens(user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut.from_user(user)


@router.post("/change-password", response_model=Message)
def change_password(body: ChangePasswordIn, request: Request, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise AppError(400, "invalid_credentials", "Current password is incorrect")
    user.password_hash = hash_password(body.new_password)
    audit(db, "auth.password_changed", "user", user.id, actor=user, request=request)
    db.commit()
    return Message(message="Password updated")
