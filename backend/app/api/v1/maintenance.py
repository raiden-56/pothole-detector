from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy import func, select, true
from sqlalchemy.orm import Session

from app.api.deps import can_manage_report, is_super, require
from app.api.serializers import task_detail, task_out
from app.core.constants import Perm, TaskStatus
from app.core.errors import bad_request, forbidden, not_found
from app.db.base import utcnow
from app.db.session import get_db
from app.models import DamageReport, MaintenanceTask, MaintenanceTeam, ReportMedia, TeamMember, User
from app.schemas.common import Message, Page
from app.schemas.maintenance import (
    TaskCreateIn,
    TaskDetail,
    TaskOut,
    TaskPatchIn,
    TaskVerifyIn,
    TeamIn,
    TeamOut,
)
from app.services import maintenance_service as svc
from app.services.audit import audit

router = APIRouter(prefix="/maintenance", tags=["maintenance"])
teams_perm = require(Perm.TEAMS_MANAGE)
tasks_perm = require(Perm.MAINTENANCE_MANAGE)


# ------------------------------------------------------------------ teams

def _team_scope(user: User):
    return true() if is_super(user) else MaintenanceTeam.department_id == user.department_id


def _get_team(db: Session, team_id: int, user: User) -> MaintenanceTeam:
    team = db.get(MaintenanceTeam, team_id)
    if team is None or (not is_super(user) and team.department_id != user.department_id):
        raise not_found("Team")
    return team


def _team_out(db: Session, t: MaintenanceTeam) -> TeamOut:
    open_tasks = db.scalar(select(func.count(MaintenanceTask.id)).where(
        MaintenanceTask.team_id == t.id, MaintenanceTask.status.in_(svc.ACTIVE_TASK))) or 0
    out = TeamOut.model_validate(t)
    out.open_tasks = open_tasks
    return out


@router.get("/teams", response_model=list[TeamOut])
def list_teams(user: User = Depends(teams_perm), db: Session = Depends(get_db)):
    teams = db.scalars(select(MaintenanceTeam).where(_team_scope(user)).order_by(MaintenanceTeam.name))
    return [_team_out(db, t) for t in teams]


@router.post("/teams", response_model=TeamOut, status_code=201)
def create_team(body: TeamIn, request: Request, user: User = Depends(teams_perm), db: Session = Depends(get_db)):
    dept_id = body.department_id if is_super(user) else user.department_id
    if dept_id is None:
        raise bad_request("department_id is required", code="department_required")
    team = MaintenanceTeam(name=body.name, department_id=dept_id, lead_user_id=body.lead_user_id, phone=body.phone,
                           specialization=body.specialization, is_active=body.is_active,
                           members=[TeamMember(**m.model_dump()) for m in body.members])
    db.add(team)
    db.flush()
    audit(db, "team.create", "team", team.id, actor=user, request=request)
    db.commit()
    return _team_out(db, team)


@router.put("/teams/{team_id}", response_model=TeamOut)
def update_team(team_id: int, body: TeamIn, request: Request, user: User = Depends(teams_perm),
                db: Session = Depends(get_db)):
    team = _get_team(db, team_id, user)
    team.name, team.lead_user_id, team.phone = body.name, body.lead_user_id, body.phone
    team.specialization, team.is_active = body.specialization, body.is_active
    if is_super(user) and body.department_id:
        team.department_id = body.department_id
    team.members = [TeamMember(**m.model_dump()) for m in body.members]
    audit(db, "team.update", "team", team.id, actor=user, request=request)
    db.commit()
    db.refresh(team)
    return _team_out(db, team)


@router.delete("/teams/{team_id}", response_model=Message)
def deactivate_team(team_id: int, request: Request, user: User = Depends(teams_perm), db: Session = Depends(get_db)):
    team = _get_team(db, team_id, user)
    team.is_active = False
    audit(db, "team.deactivate", "team", team.id, actor=user, request=request)
    db.commit()
    return Message(message="Team deactivated")


# ------------------------------------------------------------------ tasks

def _task_and_report(db: Session, task_id: int, user: User) -> tuple[MaintenanceTask, DamageReport]:
    task = db.get(MaintenanceTask, task_id)
    if task is None:
        raise not_found("Task")
    report = db.get(DamageReport, task.report_id)
    if not can_manage_report(user, report):
        raise not_found("Task")
    return task, report


@router.get("/tasks", response_model=Page[TaskOut])
def list_tasks(status: str | None = None, team_id: int | None = None, overdue: bool = False,
               page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
               user: User = Depends(tasks_perm), db: Session = Depends(get_db)):
    stmt = select(MaintenanceTask, DamageReport).join(DamageReport, DamageReport.id == MaintenanceTask.report_id)
    if not is_super(user):
        stmt = stmt.where(DamageReport.department_id == user.department_id)
    if status:
        stmt = stmt.where(MaintenanceTask.status.in_(status.split(",")))
    if team_id:
        stmt = stmt.where(MaintenanceTask.team_id == team_id)
    if overdue:
        stmt = stmt.where(MaintenanceTask.due_date < utcnow(),
                          MaintenanceTask.status.in_([TaskStatus.PENDING, TaskStatus.IN_PROGRESS]))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(stmt.order_by(MaintenanceTask.created_at.desc()).offset((page - 1) * page_size)
                      .limit(page_size)).unique().all()
    return Page(items=[task_out(t, r) for t, r in rows], total=total, page=page, page_size=page_size)


@router.post("/tasks", response_model=TaskDetail, status_code=201)
def create_task(body: TaskCreateIn, request: Request, user: User = Depends(tasks_perm), db: Session = Depends(get_db)):
    report = db.get(DamageReport, body.report_id)
    if report is None or not can_manage_report(user, report):
        raise not_found("Report")
    team = _get_team(db, body.team_id, user) if body.team_id else None
    if team is not None and not team.is_active:
        raise bad_request("Team is inactive", code="team_inactive")
    task = svc.create_task(db, report, team, user, due_date=body.due_date, priority=body.priority, notes=body.notes)
    audit(db, "task.create", "task", task.id, actor=user, request=request, details=body.model_dump(mode="json"))
    db.commit()
    db.refresh(task)
    return task_detail(task, report, {})


@router.get("/tasks/{task_id}", response_model=TaskDetail)
def get_task(task_id: int, user: User = Depends(tasks_perm), db: Session = Depends(get_db)):
    task, report = _task_and_report(db, task_id, user)
    media = {m.id: m for m in db.scalars(select(ReportMedia).where(ReportMedia.task_id == task.id))}
    return task_detail(task, report, media)


@router.patch("/tasks/{task_id}", response_model=TaskDetail)
def patch_task(task_id: int, body: TaskPatchIn, request: Request, user: User = Depends(tasks_perm),
               db: Session = Depends(get_db)):
    task, report = _task_and_report(db, task_id, user)
    changes = body.model_dump(exclude_unset=True)
    if "team_id" in changes and changes["team_id"] is not None:
        _get_team(db, changes["team_id"], user)
    for k, v in changes.items():
        setattr(task, k, v)
    audit(db, "task.update", "task", task.id, actor=user, request=request, details=body.model_dump(mode="json",
                                                                                                    exclude_unset=True))
    db.commit()
    db.refresh(task)
    media = {m.id: m for m in db.scalars(select(ReportMedia).where(ReportMedia.task_id == task.id))}
    return task_detail(task, report, media)


@router.post("/tasks/{task_id}/updates", response_model=TaskDetail, status_code=201,
             summary="Progress note, status change and/or before / after photo")
def add_update(task_id: int, request: Request,
               kind: str = Form("progress", pattern="^(progress|before|after|inspection)$"),
               note: str | None = Form(None, max_length=2000),
               status: str | None = Form(None, pattern="^(in_progress|completed|cancelled)$"),
               file: UploadFile | None = File(None),
               user: User = Depends(tasks_perm), db: Session = Depends(get_db)):
    task, report = _task_and_report(db, task_id, user)
    data = file.file.read(10 * 1024 * 1024 + 1) if file else None
    if data is not None and len(data) > 10 * 1024 * 1024:
        raise bad_request("Image too large", code="file_too_large")
    if not (note or status or data):
        raise bad_request("Provide a note, a status or a photo")
    svc.add_update(db, task, report, user, kind=kind, note=note, status=status, file_data=data)
    audit(db, "task.progress", "task", task.id, actor=user, request=request,
          details={"kind": kind, "status": status, "photo": bool(data)})
    db.commit()
    db.refresh(task)
    db.refresh(report)
    media = {m.id: m for m in db.scalars(select(ReportMedia).where(ReportMedia.task_id == task.id))}
    return task_detail(task, report, media)


@router.post("/tasks/{task_id}/verify", response_model=TaskDetail)
def verify(task_id: int, body: TaskVerifyIn, request: Request, user: User = Depends(tasks_perm),
           db: Session = Depends(get_db)):
    task, report = _task_and_report(db, task_id, user)
    if not user.has(Perm.REPORTS_REVIEW):
        raise forbidden()
    svc.verify_task(db, task, report, user, approved=body.approved, note=body.note)
    audit(db, "task.verify", "task", task.id, actor=user, request=request, details=body.model_dump())
    db.commit()
    db.refresh(task)
    db.refresh(report)
    media = {m.id: m for m in db.scalars(select(ReportMedia).where(ReportMedia.task_id == task.id))}
    return task_detail(task, report, media)


@router.get("/history", summary="Inspection / maintenance history for a location or report",
            response_model=list[TaskOut])
def history(report_id: int | None = None, since: datetime | None = None, user: User = Depends(tasks_perm),
            db: Session = Depends(get_db)):
    stmt = select(MaintenanceTask, DamageReport).join(DamageReport, DamageReport.id == MaintenanceTask.report_id)
    if not is_super(user):
        stmt = stmt.where(DamageReport.department_id == user.department_id)
    if report_id:
        stmt = stmt.where(MaintenanceTask.report_id == report_id)
    if since:
        stmt = stmt.where(MaintenanceTask.created_at >= since)
    rows = db.execute(stmt.order_by(MaintenanceTask.created_at.desc()).limit(200)).unique().all()
    return [task_out(t, r) for t, r in rows]
