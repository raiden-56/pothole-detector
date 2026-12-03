from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORM


class TeamMemberIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str | None = None
    role: str | None = None
    user_id: int | None = None


class TeamMemberOut(ORM, TeamMemberIn):
    id: int


class TeamIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    department_id: int | None = None
    lead_user_id: int | None = None
    phone: str | None = None
    specialization: str | None = None
    is_active: bool = True
    members: list[TeamMemberIn] = []


class TeamOut(ORM):
    id: int
    name: str
    department_id: int
    lead_user_id: int | None
    phone: str | None
    specialization: str | None
    is_active: bool
    members: list[TeamMemberOut]
    open_tasks: int = 0


class TaskCreateIn(BaseModel):
    report_id: int
    team_id: int | None = None
    due_date: datetime | None = None
    priority: Literal["critical", "high", "medium", "low"] = "medium"
    notes: str | None = Field(default=None, max_length=2000)


class TaskPatchIn(BaseModel):
    team_id: int | None = None
    due_date: datetime | None = None
    priority: Literal["critical", "high", "medium", "low"] | None = None
    notes: str | None = None


class TaskVerifyIn(BaseModel):
    approved: bool
    note: str | None = Field(default=None, max_length=2000)


class UpdateOut(BaseModel):
    id: int
    kind: str
    note: str | None
    status: str | None
    author_id: int | None
    media_url: str | None
    created_at: datetime


class TaskOut(BaseModel):
    id: int
    report_id: int
    report_reference: str
    report_status: str
    report_severity: str | None
    latitude: float | None
    longitude: float | None
    team_id: int | None
    team_name: str | None
    priority: str
    status: str
    due_date: datetime | None
    is_overdue: bool
    notes: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    verified_at: datetime | None


class TaskDetail(TaskOut):
    updates: list[UpdateOut]
    before_images: list[str]
    after_images: list[str]
