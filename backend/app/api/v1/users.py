from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import require
from app.core.constants import Perm, RoleName
from app.core.errors import AppError, bad_request, not_found
from app.core.security import hash_password
from app.db.session import get_db
from app.models import Department, Role, User
from app.schemas.auth import UserCreateIn, UserOut, UserUpdateIn
from app.schemas.common import Page
from app.services.audit import audit

router = APIRouter(prefix="/users", tags=["users"])
manage = require(Perm.USERS_MANAGE)


def _role(db: Session, name: str) -> Role:
    role = db.scalars(select(Role).where(Role.name == name)).first()
    if role is None:
        raise bad_request(f"Unknown role '{name}'", code="unknown_role")
    return role


def _check_scope(db: Session, role: str, department_id: int | None) -> None:
    if role == RoleName.DEPT_ADMIN and department_id is None:
        raise bad_request("Department admins must belong to a department", code="department_required")
    if department_id is not None and db.get(Department, department_id) is None:
        raise bad_request("Department does not exist", code="unknown_department")


@router.get("", response_model=Page[UserOut])
def list_users(q: str | None = None, role: str | None = None, page: int = Query(1, ge=1),
               page_size: int = Query(25, ge=1, le=100), _: User = Depends(manage), db: Session = Depends(get_db)):
    stmt = select(User).join(Role)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(or_(func.lower(User.email).like(like), func.lower(User.full_name).like(like)))
    if role:
        stmt = stmt.where(Role.name == role)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    users = db.scalars(stmt.order_by(User.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=[UserOut.from_user(u) for u in users], total=total or 0, page=page, page_size=page_size)


@router.post("", response_model=UserOut, status_code=201)
def create_user(body: UserCreateIn, request: Request, actor: User = Depends(manage), db: Session = Depends(get_db)):
    if db.scalars(select(User).where(func.lower(User.email) == body.email.lower())).first():
        raise AppError(409, "email_taken", "An account with this email already exists")
    role = _role(db, body.role)
    _check_scope(db, body.role, body.department_id)
    city_id = body.city_id
    if body.department_id and city_id is None:
        city_id = db.get(Department, body.department_id).city_id
    user = User(email=body.email.lower(), full_name=body.full_name, phone=body.phone,
                password_hash=hash_password(body.password), role_id=role.id, department_id=body.department_id,
                city_id=city_id)
    db.add(user)
    db.flush()
    audit(db, "user.create", "user", user.id, actor=actor, request=request,
          details={"email": user.email, "role": body.role})
    db.commit()
    db.refresh(user)
    return UserOut.from_user(user)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdateIn, request: Request, actor: User = Depends(manage),
                db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise not_found("User")
    changes = body.model_dump(exclude_unset=True)
    if user.id == actor.id and (changes.get("is_active") is False or
                                ("role" in changes and changes["role"] != actor.role_name)):
        raise bad_request("You cannot disable or demote your own account", code="self_lockout")
    if "role" in changes:
        user.role_id = _role(db, changes.pop("role")).id
        db.flush()
        db.refresh(user)
    for k, v in changes.items():
        setattr(user, k, v)
    _check_scope(db, user.role.name, user.department_id)
    audit(db, "user.update", "user", user.id, actor=actor, request=request,
          details=body.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(user)
    return UserOut.from_user(user)


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: int, _: User = Depends(manage), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if user is None:
        raise not_found("User")
    return UserOut.from_user(user)
