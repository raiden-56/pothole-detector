"""Maintenance task workflow; keeps report status in sync with task status."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import MediaKind, ReportStatus, TaskStatus
from app.core.errors import AppError, bad_request
from app.db.base import utcnow
from app.models import DamageReport, MaintenanceTask, MaintenanceTeam, MaintenanceUpdate, ReportMedia, User
from app.services.media import validate_upload
from app.services.notifications import notify, notify_department_admins
from app.services.report_service import change_status
from app.services.storage import get_storage

ACTIVE_TASK = {TaskStatus.PENDING, TaskStatus.IN_PROGRESS, TaskStatus.COMPLETED}
TASK_TRANSITIONS = {
    TaskStatus.PENDING: {TaskStatus.IN_PROGRESS, TaskStatus.CANCELLED},
    TaskStatus.IN_PROGRESS: {TaskStatus.COMPLETED, TaskStatus.CANCELLED},
    TaskStatus.COMPLETED: {TaskStatus.VERIFIED, TaskStatus.IN_PROGRESS},
    TaskStatus.VERIFIED: set(),
    TaskStatus.CANCELLED: set(),
}
UPDATE_KIND_TO_MEDIA = {"before": MediaKind.BEFORE, "after": MediaKind.AFTER, "progress": MediaKind.PROGRESS,
                        "inspection": MediaKind.PROGRESS}


def active_task(db: Session, report_id: int) -> MaintenanceTask | None:
    return db.scalars(select(MaintenanceTask).where(MaintenanceTask.report_id == report_id,
                                                    MaintenanceTask.status.in_(ACTIVE_TASK))).first()


def create_task(db: Session, report: DamageReport, team: MaintenanceTeam | None, actor: User, *,
                due_date: datetime | None, priority: str, notes: str | None) -> MaintenanceTask:
    if active_task(db, report.id):
        raise AppError(409, "task_exists", "This report already has an active maintenance task")
    if report.status != ReportStatus.VERIFIED:
        raise bad_request("Only verified reports can be assigned for maintenance", code="report_not_verified")
    if team is not None and report.department_id and team.department_id != report.department_id:
        raise bad_request("Team belongs to a different department", code="team_department_mismatch")
    task = MaintenanceTask(report_id=report.id, team_id=team.id if team else None, assigned_by_id=actor.id,
                           priority=priority, due_date=due_date, notes=notes)
    db.add(task)
    db.flush()
    change_status(db, report, ReportStatus.ASSIGNED, actor,
                  f"Assigned to {team.name}" if team else "Maintenance task created")
    if team and team.lead_user_id:
        notify(db, team.lead_user_id, f"New maintenance task #{task.id}",
               f"Report {report.reference} assigned to {team.name}.", kind="task", report_id=report.id,
               task_id=task.id)
    return task


def _set_task_status(db: Session, task: MaintenanceTask, report: DamageReport, to: str, actor: User,
                     note: str | None) -> None:
    if to not in TASK_TRANSITIONS.get(task.status, set()):
        raise bad_request(f"Cannot change task from '{task.status}' to '{to}'", code="invalid_transition")
    now = utcnow()
    task.status = to
    if to == TaskStatus.IN_PROGRESS:
        task.started_at = task.started_at or now
        if report.status == ReportStatus.ASSIGNED:
            change_status(db, report, ReportStatus.IN_PROGRESS, actor, note or "Repair work started")
    elif to == TaskStatus.COMPLETED:
        task.completed_at = now
        notify_department_admins(db, report.department_id, f"Task #{task.id} completed",
                                 f"Repair of {report.reference} is awaiting verification.", "task",
                                 report_id=report.id)
    elif to == TaskStatus.CANCELLED:
        if report.status in (ReportStatus.ASSIGNED, ReportStatus.IN_PROGRESS):
            if report.status == ReportStatus.IN_PROGRESS:
                change_status(db, report, ReportStatus.ASSIGNED, actor, "Task cancelled", notify_reporter=False)
            change_status(db, report, ReportStatus.VERIFIED, actor, note or "Maintenance task cancelled",
                          notify_reporter=False)


def store_task_media(db: Session, task: MaintenanceTask, report: DamageReport, data: bytes, kind: str,
                     actor: User) -> ReportMedia:
    v = validate_upload(data, allow_video=False)
    media_kind = UPDATE_KIND_TO_MEDIA.get(kind, MediaKind.PROGRESS)
    key = f"reports/{report.id}/tasks/{task.id}/{media_kind}-{uuid.uuid4().hex[:10]}.{v.ext}"
    get_storage().save(key, v.data, v.content_type)
    media = ReportMedia(report_id=report.id, task_id=task.id, kind=media_kind, storage_key=key,
                        content_type=v.content_type, size_bytes=len(v.data), width=v.width, height=v.height,
                        sha256=v.sha256, phash=v.phash, uploaded_by_id=actor.id)
    db.add(media)
    db.flush()
    return media


def add_update(db: Session, task: MaintenanceTask, report: DamageReport, actor: User, *, kind: str,
               note: str | None, status: str | None, file_data: bytes | None) -> MaintenanceUpdate:
    if task.status in (TaskStatus.VERIFIED, TaskStatus.CANCELLED):
        raise bad_request("Task is closed", code="task_closed")
    media_id = None
    if file_data:
        media_id = store_task_media(db, task, report, file_data, kind, actor).id
    if status and status != task.status:
        _set_task_status(db, task, report, status, actor, note)
    upd = MaintenanceUpdate(task_id=task.id, author_id=actor.id, kind=kind, note=note, status=status,
                            media_id=media_id)
    db.add(upd)
    task.updated_at = utcnow()
    return upd


def verify_task(db: Session, task: MaintenanceTask, report: DamageReport, actor: User, *, approved: bool,
                note: str | None) -> None:
    if task.status != TaskStatus.COMPLETED:
        raise bad_request("Only completed tasks can be verified", code="task_not_completed")
    if approved:
        has_after = db.scalars(select(ReportMedia.id).where(ReportMedia.task_id == task.id,
                                                            ReportMedia.kind == MediaKind.AFTER)).first()
        if not has_after:
            raise bad_request("Upload at least one 'after' photo before verifying the repair",
                              code="after_photo_required")
        task.status = TaskStatus.VERIFIED
        task.verified_at = utcnow()
        task.verified_by_id = actor.id
        if report.status == ReportStatus.ASSIGNED:
            change_status(db, report, ReportStatus.IN_PROGRESS, actor, "Work recorded", notify_reporter=False)
        change_status(db, report, ReportStatus.REPAIRED, actor, note or "Repair verified")
    else:
        _set_task_status(db, task, report, TaskStatus.IN_PROGRESS, actor, note)
    db.add(MaintenanceUpdate(task_id=task.id, author_id=actor.id, kind="inspection",
                             note=("Repair verified. " if approved else "Repair rejected. ") + (note or ""),
                             status=task.status))
