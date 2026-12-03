from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require, scope_ids
from app.core.constants import Perm
from app.db.session import get_db
from app.models import City, DamageReport, Department, ModelVersion, User
from app.services import analytics, predictive

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview")
def overview(days: int = Query(30, ge=7, le=365), include_demo: bool = False,
             user: User = Depends(require(Perm.ANALYTICS_VIEW)), db: Session = Depends(get_db)):
    dept, city = scope_ids(user)
    return analytics.overview(db, department_id=dept, city_id=city, include_demo=include_demo, days=days)


@router.get("/me", summary="Citizen dashboard numbers")
def my_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = dict(db.execute(select(DamageReport.status, func.count()).where(DamageReport.reporter_id == user.id)
                           .group_by(DamageReport.status)).all())
    return {"total": sum(rows.values()), "by_status": rows}


@router.get("/predictive")
def predictive_insights(months: int = Query(24, ge=1, le=120), include_demo: bool = False,
                        user: User = Depends(require(Perm.ANALYTICS_VIEW)), db: Session = Depends(get_db)):
    dept, city = scope_ids(user)
    return predictive.analyse(db, department_id=dept, city_id=city, include_demo=include_demo, months=months)


@router.get("/system")
def system(include_demo: bool = False, _: User = Depends(require(Perm.ANALYTICS_SYSTEM)),
           db: Session = Depends(get_db)):
    data = analytics.overview(db, include_demo=include_demo, days=90)
    data["departments"] = analytics.department_breakdown(db, include_demo)
    data["counts"] = {
        "users": db.scalar(select(func.count(User.id))),
        "cities": db.scalar(select(func.count(City.id))),
        "departments": db.scalar(select(func.count(Department.id))),
        "model_versions": db.scalar(select(func.count(ModelVersion.id))),
        "demo_reports": db.scalar(select(func.count(DamageReport.id)).where(DamageReport.is_demo.is_(True))),
    }
    return data
