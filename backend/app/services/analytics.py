"""Aggregations for dashboards. Portable SQL (PostgreSQL + SQLite)."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.constants import OPEN_STATUSES, ReportStatus, TaskStatus
from app.db.base import as_utc, utcnow
from app.models import DamageCategory, DamageDetection, DamageReport, Department, MaintenanceTask


def _scoped(q: Select, department_id: int | None, city_id: int | None, include_demo: bool) -> Select:
    if department_id is not None:
        q = q.where(DamageReport.department_id == department_id)
    if city_id is not None:
        q = q.where(DamageReport.city_id == city_id)
    if not include_demo:
        q = q.where(DamageReport.is_demo.is_(False))
    return q


def overview(db: Session, *, department_id: int | None = None, city_id: int | None = None,
             include_demo: bool = False, days: int = 30) -> dict:
    by_status = dict(db.execute(_scoped(select(DamageReport.status, func.count()).group_by(DamageReport.status),
                                        department_id, city_id, include_demo)).all())
    # Group by the raw column (a bound literal inside COALESCE makes SELECT and GROUP BY differ on PostgreSQL)
    by_severity = {sev or "unassessed": n for sev, n in db.execute(_scoped(
        select(DamageReport.severity, func.count())
        .where(DamageReport.status.in_(OPEN_STATUSES))
        .group_by(DamageReport.severity),
        department_id, city_id, include_demo)).all()}
    by_category = [
        {"code": code, "name": name, "color": color, "count": n}
        for code, name, color, n in db.execute(_scoped(
            select(DamageCategory.code, DamageCategory.name, DamageCategory.color, func.count(DamageDetection.id))
            .join(DamageDetection, DamageDetection.category_id == DamageCategory.id)
            .join(DamageReport, DamageReport.id == DamageDetection.report_id)
            .where(DamageDetection.verified.is_not(False))
            .group_by(DamageCategory.code, DamageCategory.name, DamageCategory.color),
            department_id, city_id, include_demo)).all()
    ]
    by_mode = dict(db.execute(_scoped(
        select(DamageReport.detection_mode, func.count()).group_by(DamageReport.detection_mode),
        department_id, city_id, include_demo)).all())

    since = utcnow() - timedelta(days=days)
    day = func.date(DamageReport.created_at)
    created = {str(d): n for d, n in db.execute(_scoped(
        select(day, func.count()).where(DamageReport.created_at >= since).group_by(day),
        department_id, city_id, include_demo)).all()}
    tq = (select(func.date(MaintenanceTask.verified_at), func.count())
          .join(DamageReport, DamageReport.id == MaintenanceTask.report_id)
          .where(MaintenanceTask.status == TaskStatus.VERIFIED, MaintenanceTask.verified_at >= since)
          .group_by(func.date(MaintenanceTask.verified_at)))
    repaired = {str(d): n for d, n in db.execute(_scoped(tq, department_id, city_id, include_demo)).all()}
    series = []
    for i in range(days, -1, -1):
        d = (utcnow() - timedelta(days=i)).date().isoformat()
        series.append({"date": d, "reported": created.get(d, 0), "repaired": repaired.get(d, 0)})

    # repair turnaround
    rows = db.execute(_scoped(
        select(DamageReport.created_at, MaintenanceTask.verified_at)
        .join(MaintenanceTask, MaintenanceTask.report_id == DamageReport.id)
        .where(MaintenanceTask.status == TaskStatus.VERIFIED), department_id, city_id, include_demo)).all()
    hours = [(as_utc(v) - as_utc(c)).total_seconds() / 3600 for c, v in rows if c and v]
    overdue = db.scalar(_scoped(
        select(func.count(MaintenanceTask.id)).join(DamageReport, DamageReport.id == MaintenanceTask.report_id)
        .where(MaintenanceTask.status.in_([TaskStatus.PENDING, TaskStatus.IN_PROGRESS]),
               MaintenanceTask.due_date < utcnow()), department_id, city_id, include_demo)) or 0

    total = sum(by_status.values())
    open_count = sum(n for s, n in by_status.items() if s in OPEN_STATUSES)
    return {
        "totals": {
            "reports": total,
            "open": open_count,
            "repaired": by_status.get(ReportStatus.REPAIRED, 0),
            "rejected": by_status.get(ReportStatus.REJECTED, 0),
            "awaiting_review": by_status.get(ReportStatus.UNDER_REVIEW, 0),
            "critical_open": by_severity.get("critical", 0),
            "overdue_tasks": overdue,
            "avg_repair_hours": round(sum(hours) / len(hours), 1) if hours else None,
        },
        "by_status": by_status,
        "by_severity": by_severity,
        "by_category": by_category,
        "by_detection_mode": by_mode,
        "timeseries": series,
    }


def department_breakdown(db: Session, include_demo: bool = False) -> list[dict]:
    q = (select(Department.id, Department.name, DamageReport.status, func.count(DamageReport.id))
         .join(DamageReport, DamageReport.department_id == Department.id)
         .group_by(Department.id, Department.name, DamageReport.status))
    if not include_demo:
        q = q.where(DamageReport.is_demo.is_(False))
    out: dict[int, dict] = {}
    for did, name, status, n in db.execute(q).all():
        row = out.setdefault(did, {"department_id": did, "name": name, "total": 0, "open": 0, "repaired": 0})
        row["total"] += n
        if status in OPEN_STATUSES:
            row["open"] += n
        if status == ReportStatus.REPAIRED:
            row["repaired"] += n
    return sorted(out.values(), key=lambda r: r["total"], reverse=True)


def parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None
