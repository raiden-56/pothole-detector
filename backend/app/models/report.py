from datetime import datetime

from sqlalchemy import Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import DetectionMode, ReportStatus
from app.db.base import Base, TimestampMixin, utcnow


class DamageCategory(TimestampMixin, Base):
    __tablename__ = "damage_categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(48), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(String(255), default="")
    severity_weight: Mapped[float] = mapped_column(Float, default=0.5)
    # Model class names (e.g. RDD2022 "D40") that map onto this category
    model_aliases: Mapped[list] = mapped_column(default=list)
    color: Mapped[str] = mapped_column(String(9), default="#D9822B")
    is_active: Mapped[bool] = mapped_column(default=True)


class DamageReport(TimestampMixin, Base):
    __tablename__ = "damage_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(24), unique=True)
    reporter_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    is_anonymous: Mapped[bool] = mapped_column(default=False)
    anon_tracking_hash: Mapped[str | None] = mapped_column(String(64))
    reporter_ip_hash: Mapped[str | None] = mapped_column(String(64))
    description: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(16), default="image")  # image | video | live
    status: Mapped[str] = mapped_column(String(20), default=ReportStatus.SUBMITTED, index=True)
    severity: Mapped[str | None] = mapped_column(String(12), index=True)
    severity_score: Mapped[float | None] = mapped_column(Float)
    severity_explanation: Mapped[dict | None]
    ai_summary: Mapped[dict | None]
    detection_mode: Mapped[str] = mapped_column(String(16), default=DetectionMode.PENDING)
    ai_message: Mapped[str | None] = mapped_column(String(500))
    model_version: Mapped[str | None] = mapped_column(String(80))
    city_id: Mapped[int | None] = mapped_column(ForeignKey("cities.id", ondelete="SET NULL"), index=True)
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id", ondelete="SET NULL"), index=True)
    road_id: Mapped[int | None] = mapped_column(ForeignKey("roads.id", ondelete="SET NULL"), index=True)
    duplicate_of_id: Mapped[int | None] = mapped_column(ForeignKey("damage_reports.id", ondelete="SET NULL"))
    is_demo: Mapped[bool] = mapped_column(default=False, index=True)
    reviewer_notes: Mapped[str | None] = mapped_column(Text)
    verified_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    verified_at: Mapped[datetime | None]
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)

    location: Mapped["ReportLocation | None"] = relationship(back_populates="report", uselist=False,
                                                             cascade="all, delete-orphan", lazy="joined")
    media: Mapped[list["ReportMedia"]] = relationship(back_populates="report", cascade="all, delete-orphan",
                                                      lazy="selectin", order_by="ReportMedia.id")
    detections: Mapped[list["DamageDetection"]] = relationship(back_populates="report",
                                                               cascade="all, delete-orphan", lazy="selectin",
                                                               order_by="DamageDetection.id")
    history: Mapped[list["ReportStatusHistory"]] = relationship(back_populates="report",
                                                                cascade="all, delete-orphan",
                                                                order_by="ReportStatusHistory.id")


class ReportLocation(Base):
    """On PostgreSQL the migration adds a generated `geom geography(Point,4326)` column + GiST index
    derived from latitude/longitude, used by ST_DWithin / ST_Distance queries."""

    __tablename__ = "report_locations"
    __table_args__ = (Index("ix_report_locations_lat_lon", "latitude", "longitude"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("damage_reports.id", ondelete="CASCADE"), unique=True)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    accuracy_m: Mapped[float | None] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(16), default="gps")  # gps | manual | exif | video
    address: Mapped[str | None] = mapped_column(String(300))
    captured_at: Mapped[datetime | None]

    report: Mapped[DamageReport] = relationship(back_populates="location")


class ReportMedia(TimestampMixin, Base):
    __tablename__ = "report_media"
    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int | None] = mapped_column(ForeignKey("damage_reports.id", ondelete="CASCADE"), index=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("maintenance_tasks.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    storage_key: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    width: Mapped[int | None]
    height: Mapped[int | None]
    sha256: Mapped[str | None] = mapped_column(String(64), index=True)
    phash: Mapped[str | None] = mapped_column(String(16), index=True)
    frame_index: Mapped[int | None]
    timestamp_s: Mapped[float | None] = mapped_column(Float)
    parent_media_id: Mapped[int | None] = mapped_column(ForeignKey("report_media.id", ondelete="SET NULL"))
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    report: Mapped[DamageReport | None] = relationship(back_populates="media")


class DamageDetection(TimestampMixin, Base):
    __tablename__ = "damage_detections"
    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("damage_reports.id", ondelete="CASCADE"), index=True)
    media_id: Mapped[int | None] = mapped_column(ForeignKey("report_media.id", ondelete="SET NULL"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("damage_categories.id"), index=True)
    raw_label: Mapped[str] = mapped_column(String(64))
    confidence: Mapped[float] = mapped_column(Float)
    x1: Mapped[float] = mapped_column(Float)
    y1: Mapped[float] = mapped_column(Float)
    x2: Mapped[float] = mapped_column(Float)
    y2: Mapped[float] = mapped_column(Float)
    area_ratio: Mapped[float] = mapped_column(Float, default=0.0)
    visual: Mapped[dict | None]
    source: Mapped[str] = mapped_column(String(16), default="model")
    track_id: Mapped[int | None]
    frame_index: Mapped[int | None]
    timestamp_s: Mapped[float | None] = mapped_column(Float)
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    verified: Mapped[bool | None]  # None = not reviewed, True = confirmed, False = false positive
    verified_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    report: Mapped[DamageReport] = relationship(back_populates="detections")
    category: Mapped[DamageCategory] = relationship(lazy="joined")


class ReportStatusHistory(TimestampMixin, Base):
    __tablename__ = "report_status_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("damage_reports.id", ondelete="CASCADE"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    changed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(Text)

    report: Mapped[DamageReport] = relationship(back_populates="history")


class DuplicateReport(TimestampMixin, Base):
    __tablename__ = "duplicate_reports"
    __table_args__ = (UniqueConstraint("report_id", "duplicate_of_id", name="uq_duplicate_pair"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("damage_reports.id", ondelete="CASCADE"), index=True)
    duplicate_of_id: Mapped[int] = mapped_column(ForeignKey("damage_reports.id", ondelete="CASCADE"), index=True)
    score: Mapped[float] = mapped_column(Float)
    distance_m: Mapped[float] = mapped_column(Float)
    hash_distance: Mapped[int | None]
    reasons: Mapped[dict] = mapped_column(default=dict)
    status: Mapped[str] = mapped_column(String(16), default="suggested")  # suggested | confirmed | dismissed
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
