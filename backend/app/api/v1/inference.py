"""Live camera inference proxy. Frames are analysed and discarded — nothing is stored until the
citizen explicitly captures and submits a report."""
from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.errors import AppError
from app.core.rate_limit import rate_limit
from app.db.session import get_db
from app.models import User
from app.services.ai_client import AIServiceError, get_ai_client
from app.services.media import validate_upload
from app.services.report_service import category_lookup

router = APIRouter(prefix="/inference", tags=["inference"])
frame_limit = rate_limit("live_frames", lambda: settings.live_frames_per_minute, 60)


@router.post("/frame", dependencies=[Depends(frame_limit)])
def detect_frame(file: UploadFile = File(...), _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = file.file.read(3 * 1024 * 1024 + 1)
    if len(data) > 3 * 1024 * 1024:
        raise AppError(413, "file_too_large", "Live frames must be under 3 MB (downscale before sending)")
    validate_upload(data, allow_video=False)
    try:
        res = get_ai_client().detect_image(data, "frame.jpg", annotate=False)
    except AIServiceError as exc:
        raise AppError(503, "ai_unavailable", "AI service is not reachable", str(exc)) from exc
    cats = category_lookup(db)
    dets = []
    for d in res.get("detections", []):
        cat = cats.get(str(d.get("label", "")).lower())
        dets.append({**d, "category_code": cat.code if cat else None, "category_name": cat.name if cat else d.get(
            "label"), "color": cat.color if cat else "#888888"})
    return {"mode": res.get("mode"), "message": res.get("message"), "image": res.get("image"), "detections": dets,
            "inference_ms": res.get("inference_ms"), "model": res.get("model")}


@router.get("/status")
def ai_status(_: User = Depends(get_current_user)):
    try:
        return {"reachable": True, **get_ai_client().model_info()}
    except AIServiceError as exc:
        return {"reachable": False, "mode": "unavailable", "message": str(exc)}
