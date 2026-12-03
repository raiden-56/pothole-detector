from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORM


class CityIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    state: str | None = None
    country: str = "India"
    center_lat: float = Field(ge=-90, le=90)
    center_lon: float = Field(ge=-180, le=180)
    radius_km: float = Field(default=30, gt=0, le=500)
    is_active: bool = True


class CityOut(ORM, CityIn):
    id: int
    created_at: datetime


class DepartmentIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    city_id: int
    contact_email: str | None = None
    contact_phone: str | None = None
    is_active: bool = True


class DepartmentOut(ORM, DepartmentIn):
    id: int
    created_at: datetime


class CategoryIn(BaseModel):
    code: str = Field(pattern=r"^[a-z0-9_]{2,48}$")
    name: str = Field(min_length=2, max_length=80)
    description: str = ""
    severity_weight: float = Field(default=0.5, ge=0, le=2)
    model_aliases: list[str] = []
    color: str = Field(default="#D9822B", pattern=r"^#[0-9A-Fa-f]{6}$")
    is_active: bool = True


class CategoryOut(ORM, CategoryIn):
    id: int


class RoleOut(BaseModel):
    id: int
    name: str
    description: str
    permissions: list[str]


class RolePermissionsIn(BaseModel):
    permissions: list[str]


class PermissionOut(ORM):
    id: int
    code: str
    description: str


class ConfigOut(BaseModel):
    key: str
    value: dict
    description: str
    updated_at: datetime | None


class ConfigIn(BaseModel):
    value: dict


class AuditOut(ORM):
    id: int
    actor_id: int | None
    action: str
    entity_type: str
    entity_id: str | None
    details: dict
    request_id: str | None
    created_at: datetime


class RoadIn(BaseModel):
    name: str
    city_id: int | None = None
    road_type: str | None = None
    osm_id: str | None = None
    wkt: str | None = Field(default=None, description="LINESTRING(lon lat, lon lat, ...) in WGS84")


class RoadOut(ORM):
    id: int
    name: str
    city_id: int | None
    road_type: str | None
    osm_id: str | None
    length_m: float | None
