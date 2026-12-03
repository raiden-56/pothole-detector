from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORM


class LocationOut(ORM):
    latitude: float
    longitude: float
    accuracy_m: float | None
    source: str
    address: str | None
    captured_at: datetime | None


class MediaOut(BaseModel):
    id: int
    kind: str
    content_type: str
    width: int | None
    height: int | None
    url: str
    frame_index: int | None = None
    timestamp_s: float | None = None
    parent_media_id: int | None = None
    task_id: int | None = None
    created_at: datetime


class DetectionOut(BaseModel):
    id: int
    media_id: int | None
    category_code: str
    category_name: str
    category_color: str
    raw_label: str
    confidence: float
    box: list[float]
    area_ratio: float
    visual: dict | None
    source: str
    track_id: int | None
    frame_index: int | None
    timestamp_s: float | None
    latitude: float | None
    longitude: float | None
    verified: bool | None


class HistoryOut(ORM):
    id: int
    from_status: str | None
    to_status: str
    changed_by_id: int | None
    note: str | None
    created_at: datetime


class ReportListItem(BaseModel):
    id: int
    reference: str
    status: str
    severity: str | None
    severity_score: float | None
    detection_mode: str
    source: str
    is_demo: bool
    is_anonymous: bool
    latitude: float | None
    longitude: float | None
    categories: list[str]
    detection_count: int
    thumbnail_url: str | None
    city_id: int | None
    department_id: int | None
    created_at: datetime
    updated_at: datetime


class ReportDetail(ReportListItem):
    description: str | None
    location: LocationOut | None
    severity_explanation: dict | None
    ai_summary: dict | None
    ai_message: str | None
    model_version: str | None
    reviewer_notes: str | None
    duplicate_of_id: int | None
    road_id: int | None
    media: list[MediaOut]
    detections: list[DetectionOut]
    history: list[HistoryOut]
    can_manage: bool = False
    active_task_id: int | None = None


class ReportCreated(BaseModel):
    id: int
    reference: str
    status: str
    tracking_token: str | None = Field(default=None,
                                       description="Only for anonymous reports — keep it to check status later")


class StatusChangeIn(BaseModel):
    status: str
    note: str | None = Field(default=None, max_length=2000)


class DetectionVerifyIn(BaseModel):
    verified: bool
    category_code: str | None = None


class ManualDetectionIn(BaseModel):
    media_id: int
    category_code: str
    box: list[float] = Field(min_length=4, max_length=4)


class DuplicateOut(BaseModel):
    id: int
    report_id: int
    duplicate_of_id: int
    duplicate_of_reference: str
    duplicate_of_status: str
    score: float
    distance_m: float
    hash_distance: int | None
    reasons: dict
    status: str
    created_at: datetime


class DuplicateActionIn(BaseModel):
    action: Literal["confirm", "dismiss"]


class AnonymousTrackOut(BaseModel):
    reference: str
    status: str
    severity: str | None
    detection_mode: str
    created_at: datetime
    updated_at: datetime
    history: list[HistoryOut]
    summary: dict | None


class ReportAssignIn(BaseModel):
    department_id: int
