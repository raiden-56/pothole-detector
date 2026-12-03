"""Auth dependencies, permission checks and department scoping."""
from __future__ import annotations

from collections.abc import Callable

import jwt
from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import and_, or_, true
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import Perm, RoleName
from app.core.errors import AppError, forbidden
from app.core.security import decode_token
from app.db.session import get_db
from app.models import DamageReport, User

oauth2 = OAuth2PasswordBearer(tokenUrl=f"{settings.api_prefix}/auth/token", auto_error=False)


def _unauthorized(msg: str = "Not authenticated") -> AppError:
    return AppError(401, "unauthorized", msg, headers={"WWW-Authenticate": "Bearer"})


def get_optional_user(token: str | None = Depends(oauth2), db: Session = Depends(get_db)) -> User | None:
    if not token:
        return None
    try:
        payload = decode_token(token, "access")
    except jwt.ExpiredSignatureError as exc:
        raise _unauthorized("Token expired") from exc
    except jwt.PyJWTError as exc:
        raise _unauthorized("Invalid token") from exc
    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise _unauthorized("Account disabled or not found")
    return user


def get_current_user(user: User | None = Depends(get_optional_user)) -> User:
    if user is None:
        raise _unauthorized()
    return user


def require(*perms: str) -> Callable[..., User]:
    def checker(user: User = Depends(get_current_user)) -> User:
        missing = [p for p in perms if not user.has(p)]
        if missing:
            raise forbidden(f"Missing permission: {', '.join(missing)}")
        return user

    return checker


def is_super(user: User) -> bool:
    return user.role_name == RoleName.SUPER_ADMIN


def report_scope(user: User):
    """SQL filter restricting which reports a user may see."""
    if is_super(user):
        return true()
    own = DamageReport.reporter_id == user.id
    if user.has(Perm.REPORTS_READ_ALL):
        if user.department_id is not None:
            return or_(own, DamageReport.department_id == user.department_id)
        if user.city_id is not None:
            return or_(own, DamageReport.city_id == user.city_id)
        return own
    return and_(own)


def can_read_report(user: User, report: DamageReport) -> bool:
    if is_super(user) or report.reporter_id == user.id:
        return True
    if user.has(Perm.REPORTS_READ_ALL):
        if user.department_id is not None:
            return report.department_id == user.department_id
        if user.city_id is not None:
            return report.city_id == user.city_id
    return False


def can_manage_report(user: User, report: DamageReport) -> bool:
    if is_super(user):
        return True
    if not user.has(Perm.REPORTS_REVIEW):
        return False
    if user.department_id is not None:
        return report.department_id == user.department_id
    return user.city_id is not None and report.city_id == user.city_id


def scope_ids(user: User) -> tuple[int | None, int | None]:
    """(department_id, city_id) filters for analytics; (None, None) for super admin."""
    if is_super(user):
        return None, None
    return user.department_id, (user.city_id if user.department_id is None else None)


def request_ip(request: Request) -> str | None:
    from app.core.rate_limit import client_ip

    return client_ip(request)
