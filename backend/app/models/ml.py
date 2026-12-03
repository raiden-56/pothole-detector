from datetime import datetime

from sqlalchemy import Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow


class ModelVersion(TimestampMixin, Base):
    __tablename__ = "model_versions"
    __table_args__ = (UniqueConstraint("name", "version", name="uq_model_name_version"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    version: Mapped[str] = mapped_column(String(40))
    framework: Mapped[str] = mapped_column(String(40), default="ultralytics-yolo")
    architecture: Mapped[str | None] = mapped_column(String(40))  # e.g. yolov8s, yolo11s
    file_uri: Mapped[str | None] = mapped_column(String(300))
    classes: Mapped[list] = mapped_column(default=list)
    input_size: Mapped[int] = mapped_column(default=640)
    training_data: Mapped[str | None] = mapped_column(String(300))
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=False)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    evaluations: Mapped[list["ModelEvaluation"]] = relationship(back_populates="model_version",
                                                                cascade="all, delete-orphan", lazy="selectin")


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"
    id: Mapped[int] = mapped_column(primary_key=True)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id", ondelete="CASCADE"), index=True)
    dataset: Mapped[str] = mapped_column(String(160))
    split: Mapped[str] = mapped_column(String(20), default="test")
    precision: Mapped[float] = mapped_column(Float)
    recall: Mapped[float] = mapped_column(Float)
    map50: Mapped[float] = mapped_column(Float)
    map50_95: Mapped[float] = mapped_column(Float)
    num_images: Mapped[int | None]
    per_class: Mapped[dict] = mapped_column(default=dict)
    notes: Mapped[str | None] = mapped_column(Text)
    evaluated_at: Mapped[datetime] = mapped_column(default=utcnow)

    model_version: Mapped[ModelVersion] = relationship(back_populates="evaluations")
