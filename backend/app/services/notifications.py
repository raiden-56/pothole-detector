from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import RoleName
from app.models import Notification, Role, User

STATUS_MESSAGES = {
    "under_review": "Your report is now under review by the road department.",
    "verified": "Your report was verified by the road department.",
    "assigned": "A maintenance team has been assigned to your report.",
    "in_progress": "Repair work on your report has started.",
    "repaired": "The damage you reported has been repaired. Thank you!",
    "rejected": "Your report was closed by the reviewer.",
}


def notify(db: Session, user_id: int | None, title: str, body: str = "", kind: str = "info",
           report_id: int | None = None, task_id: int | None = None) -> None:
    if user_id is None:
        return
    db.add(Notification(user_id=user_id, title=title, body=body, kind=kind, report_id=report_id, task_id=task_id))


def notify_department_admins(db: Session, department_id: int | None, title: str, body: str, kind: str,
                             report_id: int | None = None) -> None:
    if department_id is None:
        return
    admins = db.scalars(select(User).join(Role).where(Role.name == RoleName.DEPT_ADMIN,
                                                      User.department_id == department_id,
                                                      User.is_active.is_(True)))
    for admin in admins:
        notify(db, admin.id, title, body, kind, report_id=report_id)
