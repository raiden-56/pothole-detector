"""ORM → response model conversion (adds signed media URLs)."""
from __future__ import annotations

from app.core.constants import MediaKind
from app.db.base import as_utc, utcnow
from app.models import DamageReport, MaintenanceTask, ReportMedia
from app.schemas.maintenance import TaskDetail, TaskOut, UpdateOut
from app.schemas.report import DetectionOut, HistoryOut, LocationOut, MediaOut, ReportDetail, ReportListItem
from app.services.storage import get_storage


def media_url(m: ReportMedia) -> str:
    return get_storage().signed_url(m.storage_key)


def _thumb(r: DamageReport) -> str | None:
    by_kind = {MediaKind.ANNOTATED: None, MediaKind.IMAGE: None, MediaKind.FRAME: None}
    for m in r.media:
        if m.kind in by_kind and by_kind[m.kind] is None:
            by_kind[m.kind] = m
    pick = by_kind[MediaKind.ANNOTATED] or by_kind[MediaKind.IMAGE] or by_kind[MediaKind.FRAME]
    return media_url(pick) if pick else None


def report_list_item(r: DamageReport) -> ReportListItem:
    dets = [d for d in r.detections if d.verified is not False]
    return ReportListItem(
        id=r.id, reference=r.reference, status=r.status, severity=r.severity, severity_score=r.severity_score,
        detection_mode=r.detection_mode, source=r.source, is_demo=r.is_demo, is_anonymous=r.is_anonymous,
        latitude=r.location.latitude if r.location else None, longitude=r.location.longitude if r.location else None,
        categories=sorted({d.category.code for d in dets}), detection_count=len(dets), thumbnail_url=_thumb(r),
        city_id=r.city_id, department_id=r.department_id, created_at=r.created_at, updated_at=r.updated_at)


def report_detail(r: DamageReport, *, can_manage: bool, active_task_id: int | None) -> ReportDetail:
    base = report_list_item(r).model_dump()
    return ReportDetail(
        **base,
        description=r.description,
        location=LocationOut.model_validate(r.location) if r.location else None,
        severity_explanation=r.severity_explanation, ai_summary=r.ai_summary, ai_message=r.ai_message,
        model_version=r.model_version, reviewer_notes=r.reviewer_notes if can_manage else None,
        duplicate_of_id=r.duplicate_of_id, road_id=r.road_id,
        media=[MediaOut(id=m.id, kind=m.kind, content_type=m.content_type, width=m.width, height=m.height,
                        url=media_url(m), frame_index=m.frame_index, timestamp_s=m.timestamp_s,
                        parent_media_id=m.parent_media_id, task_id=m.task_id, created_at=m.created_at)
               for m in r.media],
        detections=[DetectionOut(
            id=d.id, media_id=d.media_id, category_code=d.category.code, category_name=d.category.name,
            category_color=d.category.color, raw_label=d.raw_label, confidence=d.confidence,
            box=[d.x1, d.y1, d.x2, d.y2], area_ratio=d.area_ratio, visual=d.visual, source=d.source,
            track_id=d.track_id, frame_index=d.frame_index, timestamp_s=d.timestamp_s, latitude=d.latitude,
            longitude=d.longitude, verified=d.verified) for d in r.detections],
        history=[HistoryOut.model_validate(h) for h in r.history],
        can_manage=can_manage, active_task_id=active_task_id,
    )


def task_out(t: MaintenanceTask, r: DamageReport) -> TaskOut:
    due = as_utc(t.due_date)
    return TaskOut(
        id=t.id, report_id=r.id, report_reference=r.reference, report_status=r.status, report_severity=r.severity,
        latitude=r.location.latitude if r.location else None, longitude=r.location.longitude if r.location else None,
        team_id=t.team_id, team_name=t.team.name if t.team else None, priority=t.priority, status=t.status,
        due_date=t.due_date, is_overdue=bool(due and due < utcnow() and t.status in ("pending", "in_progress")),
        notes=t.notes, created_at=t.created_at, started_at=t.started_at, completed_at=t.completed_at,
        verified_at=t.verified_at)


def task_detail(t: MaintenanceTask, r: DamageReport, media_by_id: dict[int, ReportMedia]) -> TaskDetail:
    task_media = [m for m in r.media if m.task_id == t.id]
    return TaskDetail(
        **task_out(t, r).model_dump(),
        updates=[UpdateOut(id=u.id, kind=u.kind, note=u.note, status=u.status, author_id=u.author_id,
                           media_url=media_url(media_by_id[u.media_id]) if u.media_id in media_by_id else None,
                           created_at=u.created_at) for u in t.updates],
        before_images=[media_url(m) for m in task_media if m.kind == MediaKind.BEFORE]
        + [media_url(m) for m in r.media if m.kind == MediaKind.IMAGE][:1],
        after_images=[media_url(m) for m in task_media if m.kind == MediaKind.AFTER],
    )
