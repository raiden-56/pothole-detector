"""Seed reference data (roles, permissions, categories, config, super admin).

    python -m app.scripts.seed                 # reference data only
    python -m app.scripts.seed --demo          # + clearly-flagged demo city, users and reports

Demo reports have is_demo=True and detections with source='demo_seed'. They are hidden from
analytics by default and labelled "DEMO" everywhere in the UI. They are not AI output.
"""
from __future__ import annotations

import argparse
import os
import random
import secrets
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constants import (
    DEFAULT_CATEGORIES,
    DEFAULT_ROLE_PERMISSIONS,
    PERMISSION_DESCRIPTIONS,
    DetectionMode,
    DetectionSource,
    ReportStatus,
    RoleName,
    TaskStatus,
)
from app.core.security import hash_password
from app.db.base import utcnow
from app.db.session import SessionLocal
from app.models import (
    City,
    DamageCategory,
    DamageDetection,
    DamageReport,
    Department,
    MaintenanceTask,
    MaintenanceTeam,
    Permission,
    ReportLocation,
    ReportStatusHistory,
    Role,
    TeamMember,
    User,
)
from app.services import severity as sev
from app.services.config_service import ensure_defaults, get_config
from app.services.summary import build_summary

CATEGORY_COLORS = {"pothole": "#C2410C", "alligator_crack": "#B45309", "longitudinal_crack": "#4D7C0F",
                   "transverse_crack": "#3F6212", "surface_deterioration": "#57534E", "damaged_patch": "#9A3412"}


def seed_reference(db: Session) -> None:
    perms = {p.code: p for p in db.scalars(select(Permission))}
    for code, desc in PERMISSION_DESCRIPTIONS.items():
        if code not in perms:
            perms[code] = Permission(code=code, description=desc)
            db.add(perms[code])
    db.flush()
    for name, codes in DEFAULT_ROLE_PERMISSIONS.items():
        role = db.scalars(select(Role).where(Role.name == name)).first()
        if role is None:
            role = Role(name=name, description=name.replace("_", " ").title())
            role.permissions = [perms[c] for c in codes]
            db.add(role)
        elif name == RoleName.SUPER_ADMIN:
            role.permissions = [perms[c] for c in codes]  # super admin always has everything
    for code, name, weight, aliases, desc in DEFAULT_CATEGORIES:
        if db.scalars(select(DamageCategory).where(DamageCategory.code == code)).first() is None:
            db.add(DamageCategory(code=code, name=name, severity_weight=weight, model_aliases=aliases,
                                  description=desc, color=CATEGORY_COLORS.get(code, "#D9822B")))
    ensure_defaults(db)
    db.flush()


def ensure_user(db: Session, email: str, password: str, name: str, role: str, **extra) -> User:
    user = db.scalars(select(User).where(User.email == email)).first()
    if user:
        return user
    role_obj = db.scalars(select(Role).where(Role.name == role)).one()
    user = User(email=email, full_name=name, password_hash=hash_password(password), role_id=role_obj.id, **extra)
    db.add(user)
    db.flush()
    return user


def seed_super_admin(db: Session) -> str | None:
    password = settings.seed_super_admin_password
    generated = None
    if db.scalars(select(User).where(User.email == settings.seed_super_admin_email)).first():
        return None
    if not password:
        password = generated = secrets.token_urlsafe(12) + "9a"
    ensure_user(db, settings.seed_super_admin_email, password, "Super Admin", RoleName.SUPER_ADMIN)
    return generated


DEMO_POINTS = [  # Bengaluru arterial roads (approximate public coordinates)
    (12.9716, 77.5946), (12.9352, 77.6245), (12.9784, 77.6408), (13.0358, 77.5970), (12.9141, 77.6101),
    (12.9592, 77.6974), (12.9698, 77.7500), (12.9250, 77.5938), (13.0068, 77.5813), (12.9850, 77.5533),
    (12.9010, 77.5850), (13.0450, 77.6200), (12.9520, 77.5800), (12.9900, 77.7100), (12.9440, 77.6700),
]


def seed_demo(db: Session) -> None:
    rnd = random.Random(42)
    city = db.scalars(select(City).where(City.name == "Bengaluru (demo)")).first()
    if city is None:
        city = City(name="Bengaluru (demo)", state="Karnataka", center_lat=12.9716, center_lon=77.5946,
                    radius_km=35)
        db.add(city)
        db.flush()
    dept = db.scalars(select(Department).where(Department.city_id == city.id)).first()
    if dept is None:
        dept = Department(name="Road Infrastructure Division (demo)", city_id=city.id,
                          contact_email="roads-demo@example.org")
        db.add(dept)
        db.flush()
    admin = ensure_user(db, "admin@demo.smartroad.local", "DemoAdmin123", "Demo Department Admin",
                        RoleName.DEPT_ADMIN, department_id=dept.id, city_id=city.id)
    citizen = ensure_user(db, "citizen@demo.smartroad.local", "DemoCitizen123", "Demo Citizen", RoleName.CITIZEN)
    team = db.scalars(select(MaintenanceTeam).where(MaintenanceTeam.department_id == dept.id)).first()
    if team is None:
        team = MaintenanceTeam(name="Pothole Response Team A (demo)", department_id=dept.id, lead_user_id=admin.id,
                               specialization="Pothole patching",
                               members=[TeamMember(name="Ravi K.", role="Supervisor"),
                                        TeamMember(name="Anita S.", role="Inspector")])
        db.add(team)
        db.flush()

    if db.scalars(select(DamageReport).where(DamageReport.is_demo.is_(True))).first():
        db.commit()
        return

    cats = list(db.scalars(select(DamageCategory)))
    cfg = get_config(db, "severity")
    statuses = [ReportStatus.UNDER_REVIEW] * 5 + [ReportStatus.VERIFIED] * 3 + [ReportStatus.ASSIGNED] * 2 + \
               [ReportStatus.IN_PROGRESS] * 2 + [ReportStatus.REPAIRED] * 2 + [ReportStatus.REJECTED]
    for i, (lat, lon) in enumerate(DEMO_POINTS):
        created = utcnow() - timedelta(days=rnd.randint(1, 200), hours=rnd.randint(0, 23))
        status = statuses[i % len(statuses)]
        r = DamageReport(reference=f"DEMO-{i + 1:04d}", reporter_id=citizen.id, status=status, is_demo=True,
                         detection_mode=DetectionMode.DEMO, city_id=city.id, department_id=dept.id,
                         description="Demo data — generated by the seed script, not a real report.",
                         ai_message="DEMO DATA: detections were seeded, not produced by a model.",
                         created_at=created, updated_at=created)
        db.add(r)
        db.flush()
        db.add(ReportLocation(report_id=r.id, latitude=lat + rnd.uniform(-0.002, 0.002),
                              longitude=lon + rnd.uniform(-0.002, 0.002), source="manual"))
        chosen = rnd.sample(cats, k=rnd.randint(1, 3))
        inputs = []
        for c in chosen:
            conf, area = round(rnd.uniform(0.4, 0.95), 2), round(rnd.uniform(0.01, 0.2), 3)
            db.add(DamageDetection(report_id=r.id, category_id=c.id, raw_label=c.code, confidence=conf, x1=0, y1=0,
                                   x2=0, y2=0, area_ratio=area, source=DetectionSource.DEMO_SEED))
            inputs.append(sev.DetectionInput(c.code, c.name, c.severity_weight, conf, area))
        res = sev.assess(inputs, cfg)
        r.severity, r.severity_score, r.severity_explanation = res.level, res.score, res.explanation
        r.ai_summary = build_summary(
            detections=[{"category": d.category_code, "category_name": d.category_name, "confidence": d.confidence}
                        for d in inputs], severity=res.level, severity_score=res.score, latitude=lat,
            longitude=lon, address=None, mode=DetectionMode.DEMO, source="image")
        db.add(ReportStatusHistory(report_id=r.id, to_status=ReportStatus.SUBMITTED, created_at=created,
                                   note="Demo seed"))
        if status != ReportStatus.UNDER_REVIEW:
            db.add(ReportStatusHistory(report_id=r.id, from_status=ReportStatus.UNDER_REVIEW, to_status=status,
                                       changed_by_id=admin.id, created_at=created + timedelta(days=1),
                                       note="Demo seed"))
        if status in (ReportStatus.ASSIGNED, ReportStatus.IN_PROGRESS, ReportStatus.REPAIRED):
            task_status = {ReportStatus.ASSIGNED: TaskStatus.PENDING, ReportStatus.IN_PROGRESS: TaskStatus.IN_PROGRESS,
                           ReportStatus.REPAIRED: TaskStatus.VERIFIED}[status]
            db.add(MaintenanceTask(report_id=r.id, team_id=team.id, assigned_by_id=admin.id, status=task_status,
                                   priority=res.level or "medium", due_date=created + timedelta(days=10),
                                   created_at=created + timedelta(days=1),
                                   verified_at=created + timedelta(days=8) if status == ReportStatus.REPAIRED
                                   else None, notes="Demo task"))
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="also create flagged demo data")
    args = parser.parse_args()
    with SessionLocal() as db:
        seed_reference(db)
        generated = seed_super_admin(db)
        db.commit()
        if args.demo or os.getenv("SEED_DEMO") == "1":
            seed_demo(db)
    print("Reference data seeded.")
    if generated:
        print(f"Super admin created: {settings.seed_super_admin_email} / {generated}  (change it after login)")
    if args.demo:
        print("Demo accounts: admin@demo.smartroad.local / DemoAdmin123, citizen@demo.smartroad.local / "
              "DemoCitizen123")


if __name__ == "__main__":
    main()
