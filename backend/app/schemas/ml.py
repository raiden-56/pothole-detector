from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORM


class EvaluationIn(BaseModel):
    dataset: str = Field(min_length=2, max_length=160)
    split: str = "test"
    precision: float = Field(ge=0, le=1)
    recall: float = Field(ge=0, le=1)
    map50: float = Field(ge=0, le=1)
    map50_95: float = Field(ge=0, le=1)
    num_images: int | None = None
    per_class: dict = {}
    notes: str | None = None


class EvaluationOut(ORM, EvaluationIn):
    id: int
    model_version_id: int
    evaluated_at: datetime


class ModelVersionIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    version: str = Field(min_length=1, max_length=40)
    framework: str = "ultralytics-yolo"
    architecture: str | None = None
    file_uri: str | None = None
    classes: list[str] = []
    input_size: int = 640
    training_data: str | None = None
    notes: str | None = None


class ModelVersionOut(ORM, ModelVersionIn):
    id: int
    is_active: bool
    created_at: datetime
    evaluations: list[EvaluationOut]
