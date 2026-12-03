from datetime import datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import TaskStatus
from app.db.base import Base, TimestampMixin, utcnow
from app.models.org import MaintenanceTeam


class MaintenanceTask(TimestampMixin, Base):
    __tablename__ = "maintenance_tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("damage_reports.id", ondelete="CASCADE"), index=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("maintenance_teams.id", ondelete="SET NULL"), index=True)
    assigned_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    priority: Mapped[str] = mapped_column(String(12), default="medium")
    status: Mapped[str] = mapped_column(String(16), default=TaskStatus.PENDING, index=True)
    due_date: Mapped[datetime | None] = mapped_column(index=True)
    notes: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None]
    completed_at: Mapped[datetime | None]
    verified_at: Mapped[datetime | None]
    verified_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    team: Mapped[MaintenanceTeam | None] = relationship(lazy="joined")
    updates: Mapped[list["MaintenanceUpdate"]] = relationship(back_populates="task", cascade="all, delete-orphan",
                                                             order_by="MaintenanceUpdate.id", lazy="selectin")


class MaintenanceUpdate(TimestampMixin, Base):
    __tablename__ = "maintenance_updates"
    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("maintenance_tasks.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(16), default="progress")  # progress | before | after | inspection
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(String(16))
    media_id: Mapped[int | None] = mapped_column(ForeignKey("report_media.id", ondelete="SET NULL"))

    task: Mapped[MaintenanceTask] = relationship(back_populates="updates")
