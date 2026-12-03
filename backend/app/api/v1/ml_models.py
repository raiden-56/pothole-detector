"""Model registry, evaluation metrics, AI service status, and training-data export
(admin-verified detections → YOLO format) which closes the annotation loop."""
import io
import zipfile

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.deps import require
from app.core.constants import MediaKind, Perm
from app.core.errors import AppError, not_found
from app.db.session import get_db
from app.models import DamageCategory, DamageDetection, ModelEvaluation, ModelVersion, ReportMedia, User
from app.schemas.common import Message
from app.schemas.ml import EvaluationIn, EvaluationOut, ModelVersionIn, ModelVersionOut
from app.services.ai_client import AIServiceError, get_ai_client
from app.services.audit import audit
from app.services.storage import get_storage

router = APIRouter(prefix="/models", tags=["model monitoring"])
manage = require(Perm.MODELS_MANAGE)


@router.get("", response_model=list[ModelVersionOut])
def list_models(_: User = Depends(manage), db: Session = Depends(get_db)):
    return db.scalars(select(ModelVersion).order_by(ModelVersion.created_at.desc())).all()


@router.post("", response_model=ModelVersionOut, status_code=201)
def register_model(body: ModelVersionIn, request: Request, user: User = Depends(manage),
                   db: Session = Depends(get_db)):
    if db.scalars(select(ModelVersion).where(ModelVersion.name == body.name,
                                             ModelVersion.version == body.version)).first():
        raise AppError(409, "exists", "This model name/version is already registered")
    mv = ModelVersion(**body.model_dump(), created_by_id=user.id)
    db.add(mv)
    db.flush()
    audit(db, "model.register", "model_version", mv.id, actor=user, request=request,
          details={"name": mv.name, "version": mv.version})
    db.commit()
    db.refresh(mv)
    return mv


@router.post("/{model_id}/activate", response_model=Message,
             summary="Mark as the active version in the registry (deploy the file to the AI service separately)")
def activate(model_id: int, request: Request, user: User = Depends(manage), db: Session = Depends(get_db)):
    mv = db.get(ModelVersion, model_id)
    if mv is None:
        raise not_found("Model version")
    db.execute(update(ModelVersion).values(is_active=False))
    mv.is_active = True
    audit(db, "model.activate", "model_version", mv.id, actor=user, request=request)
    db.commit()
    return Message(message=f"{mv.name}:{mv.version} marked active")


@router.post("/{model_id}/evaluations", response_model=EvaluationOut, status_code=201)
def add_evaluation(model_id: int, body: EvaluationIn, request: Request, user: User = Depends(manage),
                   db: Session = Depends(get_db)):
    mv = db.get(ModelVersion, model_id)
    if mv is None:
        raise not_found("Model version")
    ev = ModelEvaluation(model_version_id=mv.id, **body.model_dump())
    db.add(ev)
    db.flush()
    audit(db, "model.evaluation", "model_version", mv.id, actor=user, request=request,
          details={"dataset": body.dataset, "map50": body.map50})
    db.commit()
    db.refresh(ev)
    return ev


@router.get("/ai-service", summary="What the AI service is actually running right now")
def ai_service_status(_: User = Depends(manage), db: Session = Depends(get_db)):
    active = db.scalars(select(ModelVersion).where(ModelVersion.is_active.is_(True))).first()
    try:
        info = {"reachable": True, **get_ai_client().model_info()}
    except AIServiceError as exc:
        info = {"reachable": False, "mode": "unavailable", "message": str(exc)}
    running = (info.get("model") or {})
    info["registry_active"] = f"{active.name}:{active.version}" if active else None
    info["matches_registry"] = bool(active and running.get("name") == active.name
                                    and str(running.get("version")) == active.version)
    return info


@router.get("/training-export", summary="Download admin-verified annotations as a YOLO dataset (zip)")
def training_export(request: Request, limit: int = Query(2000, le=10_000), user: User = Depends(manage),
                    db: Session = Depends(get_db)):
    cats = db.scalars(select(DamageCategory).where(DamageCategory.is_active.is_(True))
                      .order_by(DamageCategory.id)).all()
    idx = {c.id: i for i, c in enumerate(cats)}
    dets = db.scalars(select(DamageDetection).where(DamageDetection.verified.is_(True),
                                                    DamageDetection.media_id.is_not(None))).all()
    by_media: dict[int, list[DamageDetection]] = {}
    for d in dets:
        if d.category_id in idx:
            by_media.setdefault(d.media_id, []).append(d)
    storage = get_storage()
    buf = io.BytesIO()
    written = 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for media_id, items in list(by_media.items())[:limit]:
            m = db.get(ReportMedia, media_id)
            if m is None or m.kind not in (MediaKind.IMAGE, MediaKind.FRAME) or not m.width or not m.height:
                continue
            try:
                data = storage.read(m.storage_key)
            except Exception:  # noqa: BLE001 - skip missing files
                continue
            stem = f"sr_{m.report_id}_{m.id}"
            ext = m.storage_key.rsplit(".", 1)[-1]
            zf.writestr(f"images/{stem}.{ext}", data)
            lines = []
            for d in items:
                cx = ((d.x1 + d.x2) / 2) / m.width
                cy = ((d.y1 + d.y2) / 2) / m.height
                w = (d.x2 - d.x1) / m.width
                h = (d.y2 - d.y1) / m.height
                lines.append(f"{idx[d.category_id]} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")
            zf.writestr(f"labels/{stem}.txt", "\n".join(lines) + "\n")
            written += 1
        names = "\n".join(f"  {i}: {c.code}" for i, c in enumerate(cats))
        zf.writestr("data.yaml", f"# SmartRoad AI verified annotations ({written} images)\n"
                                 f"path: .\ntrain: images\nval: images\nnames:\n{names}\n")
        zf.writestr("README.txt", "Images and labels verified by department admins in SmartRoad AI.\n"
                                  "Merge with RDD2022 using ai-service/training/merge_datasets.py.\n"
                                  "Citizen photos may contain personal data (faces, plates): review consent and "
                                  "blur before sharing outside your organisation.\n")
    audit(db, "model.training_export", "dataset", None, actor=user, request=request, details={"images": written})
    db.commit()
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/zip",
                             headers={"Content-Disposition": "attachment; filename=smartroad-verified-yolo.zip"})
