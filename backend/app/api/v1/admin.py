"""Super-admin administration: cities, departments, roads, categories, roles, config, audit."""
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require
from app.core.constants import RoleName, Perm
from app.core.errors import AppError, bad_request, not_found
from app.db.session import get_db
from app.models import AuditLog, City, DamageCategory, Department, Permission, Road, Role, SystemConfig, User
from app.schemas.admin import (
    AuditOut,
    CategoryIn,
    CategoryOut,
    CityIn,
    CityOut,
    ConfigIn,
    ConfigOut,
    DepartmentIn,
    DepartmentOut,
    PermissionOut,
    RoadIn,
    RoadOut,
    RoleOut,
    RolePermissionsIn,
)
from app.schemas.common import Page
from app.services.audit import audit
from app.services.config_service import DEFAULTS, get_config, set_config
from app.services.geo import set_road_geometry

router = APIRouter(prefix="/admin", tags=["administration"])


def _crud_update(obj, body) -> dict:
    data = body.model_dump()
    for k, v in data.items():
        setattr(obj, k, v)
    return data


# ------------------------------------------------------------------ cities (readable by any signed-in user)

@router.get("/cities", response_model=list[CityOut])
def list_cities(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(select(City).order_by(City.name)).all()


@router.post("/cities", response_model=CityOut, status_code=201)
def create_city(body: CityIn, request: Request, user: User = Depends(require(Perm.CITIES_MANAGE)),
                db: Session = Depends(get_db)):
    city = City(**body.model_dump())
    db.add(city)
    db.flush()
    audit(db, "city.create", "city", city.id, actor=user, request=request, details=body.model_dump())
    db.commit()
    return city


@router.put("/cities/{city_id}", response_model=CityOut)
def update_city(city_id: int, body: CityIn, request: Request, user: User = Depends(require(Perm.CITIES_MANAGE)),
                db: Session = Depends(get_db)):
    city = db.get(City, city_id)
    if city is None:
        raise not_found("City")
    audit(db, "city.update", "city", city.id, actor=user, request=request, details=_crud_update(city, body))
    db.commit()
    return city


# ------------------------------------------------------------------ departments

@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(city_id: int | None = None, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = select(Department).order_by(Department.name)
    if city_id:
        stmt = stmt.where(Department.city_id == city_id)
    return db.scalars(stmt).all()


@router.post("/departments", response_model=DepartmentOut, status_code=201)
def create_department(body: DepartmentIn, request: Request,
                      user: User = Depends(require(Perm.DEPARTMENTS_MANAGE)), db: Session = Depends(get_db)):
    if db.get(City, body.city_id) is None:
        raise bad_request("City does not exist", code="unknown_city")
    dept = Department(**body.model_dump())
    db.add(dept)
    db.flush()
    audit(db, "department.create", "department", dept.id, actor=user, request=request, details=body.model_dump())
    db.commit()
    return dept


@router.put("/departments/{dept_id}", response_model=DepartmentOut)
def update_department(dept_id: int, body: DepartmentIn, request: Request,
                      user: User = Depends(require(Perm.DEPARTMENTS_MANAGE)), db: Session = Depends(get_db)):
    dept = db.get(Department, dept_id)
    if dept is None:
        raise not_found("Department")
    audit(db, "department.update", "department", dept.id, actor=user, request=request,
          details=_crud_update(dept, body))
    db.commit()
    return dept


# ------------------------------------------------------------------ roads

@router.get("/roads", response_model=list[RoadOut])
def list_roads(city_id: int | None = None, q: str | None = None, _: User = Depends(require(Perm.REPORTS_READ_ALL)),
               db: Session = Depends(get_db)):
    stmt = select(Road).order_by(Road.name).limit(500)
    if city_id:
        stmt = stmt.where(Road.city_id == city_id)
    if q:
        stmt = stmt.where(Road.name.ilike(f"%{q}%"))
    return db.scalars(stmt).all()


@router.post("/roads", response_model=RoadOut, status_code=201)
def create_road(body: RoadIn, request: Request, user: User = Depends(require(Perm.CITIES_MANAGE)),
                db: Session = Depends(get_db)):
    if body.wkt and not body.wkt.upper().startswith("LINESTRING"):
        raise bad_request("wkt must be a LINESTRING", code="invalid_geometry")
    road = Road(name=body.name, city_id=body.city_id, road_type=body.road_type, osm_id=body.osm_id)
    db.add(road)
    db.flush()
    if body.wkt:
        set_road_geometry(db, road.id, body.wkt)
    audit(db, "road.create", "road", road.id, actor=user, request=request, details={"name": body.name})
    db.commit()
    db.refresh(road)
    return road


# ------------------------------------------------------------------ categories

@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    """Public: needed by the reporting UI and the live camera overlay."""
    return db.scalars(select(DamageCategory).order_by(DamageCategory.id)).all()


@router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(body: CategoryIn, request: Request, user: User = Depends(require(Perm.CATEGORIES_MANAGE)),
                    db: Session = Depends(get_db)):
    if db.scalars(select(DamageCategory).where(DamageCategory.code == body.code)).first():
        raise AppError(409, "exists", "Category code already exists")
    cat = DamageCategory(**body.model_dump())
    db.add(cat)
    db.flush()
    audit(db, "category.create", "category", cat.id, actor=user, request=request, details=body.model_dump())
    db.commit()
    return cat


@router.put("/categories/{cat_id}", response_model=CategoryOut)
def update_category(cat_id: int, body: CategoryIn, request: Request,
                    user: User = Depends(require(Perm.CATEGORIES_MANAGE)), db: Session = Depends(get_db)):
    cat = db.get(DamageCategory, cat_id)
    if cat is None:
        raise not_found("Category")
    if body.code != cat.code:
        raise bad_request("Category codes are immutable (they are referenced by models and history)")
    audit(db, "category.update", "category", cat.id, actor=user, request=request, details=_crud_update(cat, body))
    db.commit()
    return cat


# ------------------------------------------------------------------ roles & permissions

@router.get("/permissions", response_model=list[PermissionOut])
def list_permissions(_: User = Depends(require(Perm.ROLES_MANAGE)), db: Session = Depends(get_db)):
    return db.scalars(select(Permission).order_by(Permission.code)).all()


@router.get("/roles", response_model=list[RoleOut])
def list_roles(_: User = Depends(require(Perm.ROLES_MANAGE)), db: Session = Depends(get_db)):
    return [RoleOut(id=r.id, name=r.name, description=r.description, permissions=sorted(r.permission_codes))
            for r in db.scalars(select(Role).order_by(Role.id))]


@router.put("/roles/{role_id}/permissions", response_model=RoleOut)
def set_role_permissions(role_id: int, body: RolePermissionsIn, request: Request,
                         user: User = Depends(require(Perm.ROLES_MANAGE)), db: Session = Depends(get_db)):
    role = db.get(Role, role_id)
    if role is None:
        raise not_found("Role")
    if role.name == RoleName.SUPER_ADMIN:
        raise bad_request("Super admin permissions cannot be reduced", code="protected_role")
    perms = db.scalars(select(Permission).where(Permission.code.in_(body.permissions))).all()
    unknown = set(body.permissions) - {p.code for p in perms}
    if unknown:
        raise bad_request("Unknown permissions", sorted(unknown))
    before = sorted(role.permission_codes)
    role.permissions = list(perms)
    audit(db, "role.permissions", "role", role.id, actor=user, request=request,
          details={"before": before, "after": sorted(body.permissions)})
    db.commit()
    return RoleOut(id=role.id, name=role.name, description=role.description, permissions=sorted(role.permission_codes))


# ------------------------------------------------------------------ system configuration

@router.get("/config", response_model=list[ConfigOut])
def list_config(_: User = Depends(require(Perm.CONFIG_MANAGE)), db: Session = Depends(get_db)):
    out = []
    for key in sorted(set(DEFAULTS) | set(db.scalars(select(SystemConfig.key)))):
        row = db.get(SystemConfig, key)
        out.append(ConfigOut(key=key, value=get_config(db, key), description=row.description if row else
                             DEFAULTS.get(key, ({}, ""))[1], updated_at=row.updated_at if row else None))
    return out


@router.put("/config/{key}", response_model=ConfigOut)
def put_config(key: str, body: ConfigIn, request: Request, user: User = Depends(require(Perm.CONFIG_MANAGE)),
               db: Session = Depends(get_db)):
    if key not in DEFAULTS:
        raise bad_request("Unknown configuration key", {"allowed": sorted(DEFAULTS)})
    if key == "severity":
        t = body.value.get("thresholds", {})
        if t and not (float(t.get("critical", 75)) > float(t.get("high", 55)) > float(t.get("medium", 30)) > 0):
            raise bad_request("Thresholds must satisfy critical > high > medium > 0")
    before = get_config(db, key)
    row = set_config(db, key, body.value, user.id)
    audit(db, "config.update", "config", key, actor=user, request=request, details={"before": before,
                                                                                    "after": body.value})
    db.commit()
    return ConfigOut(key=key, value=get_config(db, key), description=row.description, updated_at=row.updated_at)


# ------------------------------------------------------------------ audit logs

@router.get("/audit-logs", response_model=Page[AuditOut])
def audit_logs(action: str | None = None, actor_id: int | None = None, entity_type: str | None = None,
               date_from: datetime | None = None, page: int = Query(1, ge=1), page_size: int = Query(50, le=200),
               _: User = Depends(require(Perm.AUDIT_VIEW)), db: Session = Depends(get_db)):
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action.like(f"{action}%"))
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if date_from:
        stmt = stmt.where(AuditLog.created_at >= date_from)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(AuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size)).all()
    return Page(items=[AuditOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)
