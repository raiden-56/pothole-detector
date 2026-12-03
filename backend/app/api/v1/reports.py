from __future__ import annotations

import csv
import io
import json
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import Select, and_, func, select
from sqlalchemy.orm import Session

from app.api.deps import (
    can_manage_report,
    get_current_user,
    get_optional_user,
    report_scope,
    request_ip,
    require,
)
from app.api.serializers import report_detail, report_list_item
from app.core.config import settings
from app.core.constants import (
    MANUAL_STATUSES,
    DetectionSource,
    Perm,
    ReportStatus,
)
from app.core.errors import AppError, bad_request, forbidden, not_found
from app.core.rate_limit import rate_limit
from app.core.security import hash_token
from app.db.session import get_db
from app.models import (
    DamageCategory,
    DamageDetection,
    DamageReport,
    Department,
    DuplicateReport,
    ReportLocation,
    ReportMedia,
    User,
)
from app.schemas.common import Message, Page
from app.schemas.report import (
    AnonymousTrackOut,
    DetectionVerifyIn,
    DuplicateActionIn,
    DuplicateOut,
    HistoryOut,
    ManualDetectionIn,
    ReportAssignIn,
    ReportCreated,
    ReportDetail,
    ReportListItem,
    StatusChangeIn,
)
from app.services.audit import audit
from app.services.config_service import get_config
from app.services.maintenance_service import active_task
from app.services.report_service import (
    change_status,
    create_report,
    ensure_report_access,
    process_report_ai,
    recompute_assessment,
)

router = APIRouter(prefix="/reports", tags=["reports"])

report_limit = rate_limit("reports", lambda: settings.reports_per_hour, 3600)
anon_limit = rate_limit("anon_reports", lambda: settings.anon_reports_per_hour, 3600)


# ------------------------------------------------------------------ helpers

def _read_uploads(files: list[UploadFile]) -> list[tuple[str, bytes]]:
    cap = max(settings.max_image_mb, settings.max_video_mb) * 1024 * 1024
    out = []
    for f in files:
        data = f.file.read(cap + 1)
        if len(data) > cap:
            raise AppError(413, "file_too_large", "File exceeds the maximum upload size")
        out.append((f.filename or "upload", data))
    return out


def _parse_track(gps_track: str | None) -> list[dict] | None:
    if not gps_track:
        return None
    try:
        track = json.loads(gps_track)
        cleaned = [{"t": float(p["t"]), "lat": float(p["lat"]), "lon": float(p["lon"])} for p in track]
    except (ValueError, KeyError, TypeError) as exc:
        raise bad_request("gps_track must be a JSON list of {t, lat, lon}", code="invalid_gps_track") from exc
    if len(cleaned) > 20_000:
        raise bad_request("gps_track too long", code="invalid_gps_track")
    return sorted(cleaned, key=lambda p: p["t"])


def _get_report(db: Session, report_id: int) -> DamageReport:
    r = db.get(DamageReport, report_id)
    if r is None:
        raise not_found("Report")
    return r


def _managed_report(db: Session, report_id: int, user: User) -> DamageReport:
    r = _get_report(db, report_id)
    if not can_manage_report(user, r):
        raise forbidden("This report belongs to another department")
    return r


def _filtered(user: User, *, status: str | None, severity: str | None, category: str | None,
              date_from: datetime | None, date_to: datetime | None, mine: bool, include_demo: bool,
              city_id: int | None, department_id: int | None, bbox: str | None, q: str | None,
              detection_mode: str | None) -> Select:
    stmt = select(DamageReport).where(report_scope(user))
    if mine:
        stmt = stmt.where(DamageReport.reporter_id == user.id)
    if status:
        stmt = stmt.where(DamageReport.status.in_(status.split(",")))
    if severity:
        stmt = stmt.where(DamageReport.severity.in_(severity.split(",")))
    if detection_mode:
        stmt = stmt.where(DamageReport.detection_mode == detection_mode)
    if category:
        sub = (select(DamageDetection.report_id).join(DamageCategory)
               .where(DamageCategory.code.in_(category.split(",")), DamageDetection.verified.is_not(False)))
        stmt = stmt.where(DamageReport.id.in_(sub))
    if date_from:
        stmt = stmt.where(DamageReport.created_at >= date_from)
    if date_to:
        stmt = stmt.where(DamageReport.created_at <= date_to)
    if not include_demo:
        stmt = stmt.where(DamageReport.is_demo.is_(False))
    if city_id:
        stmt = stmt.where(DamageReport.city_id == city_id)
    if department_id:
        stmt = stmt.where(DamageReport.department_id == department_id)
    if q:
        stmt = stmt.where(DamageReport.reference.ilike(f"%{q.strip()}%"))
    if bbox:
        try:
            min_lon, min_lat, max_lon, max_lat = (float(x) for x in bbox.split(","))
        except ValueError as exc:
            raise bad_request("bbox must be min_lon,min_lat,max_lon,max_lat") from exc
        loc = select(ReportLocation.report_id).where(and_(ReportLocation.latitude.between(min_lat, max_lat),
                                                          ReportLocation.longitude.between(min_lon, max_lon)))
        stmt = stmt.where(DamageReport.id.in_(loc))
    return stmt


def filter_params(status: str | None = None, severity: str | None = None, category: str | None = None,
                  date_from: datetime | None = None, date_to: datetime | None = None, mine: bool = False,
                  include_demo: bool = False, city_id: int | None = None, department_id: int | None = None,
                  bbox: str | None = None, q: str | None = None, detection_mode: str | None = None) -> dict:
    return locals()


# ------------------------------------------------------------------ create

@router.post("", response_model=ReportCreated, status_code=201, dependencies=[Depends(report_limit)])
def submit_report(
    request: Request,
    background: BackgroundTasks,
    files: list[UploadFile] = File(..., description="1-5 images, or a single video"),
    latitude: float | None = Form(None),
    longitude: float | None = Form(None),
    accuracy_m: float | None = Form(None),
    location_source: str = Form("gps", pattern="^(gps|manual)$"),
    description: str | None = Form(None, max_length=2000),
    source: str = Form("image", pattern="^(image|live|video)$"),
    captured_at: datetime | None = Form(None),
    gps_track: str | None = Form(None, description="Video only: JSON [{t, lat, lon}] (t = seconds from start)"),
    user: User = Depends(require(Perm.REPORTS_CREATE)),
    db: Session = Depends(get_db),
):
    track = _parse_track(gps_track)
    report, _ = create_report(db, files=_read_uploads(files), latitude=latitude, longitude=longitude,
                              accuracy_m=accuracy_m, location_source=location_source, description=description,
                              source=source, captured_at=captured_at, reporter=user, ip=request_ip(request),
                              gps_track=track, max_files=settings.max_files_per_report)
    audit(db, "report.create", "report", report.id, actor=user, request=request)
    db.commit()
    background.add_task(process_report_ai, report.id, track)
    return ReportCreated(id=report.id, reference=report.reference, status=report.status)


@router.post("/anonymous", response_model=ReportCreated, status_code=201, dependencies=[Depends(anon_limit)])
def submit_anonymous(
    request: Request,
    background: BackgroundTasks,
    files: list[UploadFile] = File(...),
    latitude: float | None = Form(None),
    longitude: float | None = Form(None),
    accuracy_m: float | None = Form(None),
    location_source: str = Form("gps", pattern="^(gps|manual)$"),
    description: str | None = Form(None, max_length=1000),
    website: str | None = Form(None, description="Honeypot — must be left empty"),
    db: Session = Depends(get_db),
):
    if not settings.allow_anonymous_reports or not get_config(db, "anonymous_reports").get("enabled", True):
        raise AppError(403, "anonymous_disabled", "Anonymous reporting is disabled; please sign in")
    if website:
        raise bad_request("Submission rejected", code="spam_detected")
    uploads = _read_uploads(files)
    if len(uploads) > 3:
        raise bad_request("Anonymous reports accept at most 3 files", code="too_many_files")
    report, token = create_report(db, files=uploads, latitude=latitude, longitude=longitude, accuracy_m=accuracy_m,
                                  location_source=location_source, description=description, source="image",
                                  captured_at=None, reporter=None, ip=request_ip(request), max_files=3)
    audit(db, "report.create_anonymous", "report", report.id, request=request)
    db.commit()
    background.add_task(process_report_ai, report.id, None)
    return ReportCreated(id=report.id, reference=report.reference, status=report.status, tracking_token=token)


@router.get("/track/{reference}", response_model=AnonymousTrackOut)
def track_anonymous(reference: str, token: str = Query(..., min_length=8), db: Session = Depends(get_db)):
    r = db.scalars(select(DamageReport).where(DamageReport.reference == reference)).first()
    if r is None or not r.anon_tracking_hash or r.anon_tracking_hash != hash_token(token):
        raise not_found("Report")
    return AnonymousTrackOut(reference=r.reference, status=r.status, severity=r.severity,
                             detection_mode=r.detection_mode, created_at=r.created_at, updated_at=r.updated_at,
                             history=[HistoryOut.model_validate(h) for h in r.history], summary=r.ai_summary)


# ------------------------------------------------------------------ read

@router.get("", response_model=Page[ReportListItem])
def list_reports(filters: dict = Depends(filter_params), page: int = Query(1, ge=1),
                 page_size: int = Query(20, ge=1, le=100),
                 sort: str = Query("created_at", pattern="^(created_at|severity_score|updated_at)$"),
                 order: str = Query("desc", pattern="^(asc|desc)$"),
                 user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = _filtered(user, **filters)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    col = getattr(DamageReport, sort)
    col = col.desc().nulls_last() if order == "desc" else col.asc().nulls_last()
    rows = db.scalars(stmt.order_by(col, DamageReport.id.desc()).offset((page - 1) * page_size)
                      .limit(page_size)).unique().all()
    return Page(items=[report_list_item(r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/export.csv", response_class=StreamingResponse)
def export_csv(request: Request, filters: dict = Depends(filter_params),
               user: User = Depends(require(Perm.REPORTS_EXPORT)), db: Session = Depends(get_db)):
    rows = db.scalars(_filtered(user, **filters).order_by(DamageReport.created_at.desc()).limit(10_000)).unique()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["reference", "status", "severity", "severity_score", "detection_mode", "categories", "detections",
                "latitude", "longitude", "city_id", "department_id", "is_demo", "created_at", "updated_at"])
    for r in rows:
        dets = [d for d in r.detections if d.verified is not False]
        w.writerow([r.reference, r.status, r.severity or "", r.severity_score or "", r.detection_mode,
                    ";".join(sorted({d.category.code for d in dets})), len(dets),
                    r.location.latitude if r.location else "", r.location.longitude if r.location else "",
                    r.city_id or "", r.department_id or "", r.is_demo, r.created_at.isoformat(),
                    r.updated_at.isoformat()])
    audit(db, "report.export", "report", None, actor=user, request=request, details={"format": "csv"})
    db.commit()
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=smartroad-reports.csv"})


@router.get("/export.geojson")
def export_geojson(request: Request, filters: dict = Depends(filter_params),
                   user: User = Depends(require(Perm.REPORTS_EXPORT)), db: Session = Depends(get_db)):
    rows = db.scalars(_filtered(user, **filters).limit(10_000)).unique()
    features = []
    for r in rows:
        if not r.location:
            continue
        features.append({"type": "Feature",
                         "geometry": {"type": "Point", "coordinates": [r.location.longitude, r.location.latitude]},
                         "properties": {"reference": r.reference, "status": r.status, "severity": r.severity,
                                        "detection_mode": r.detection_mode, "is_demo": r.is_demo,
                                        "created_at": r.created_at.isoformat()}})
    audit(db, "report.export", "report", None, actor=user, request=request, details={"format": "geojson"})
    db.commit()
    return {"type": "FeatureCollection", "features": features}


@router.get("/{report_id}", response_model=ReportDetail)
def get_report(report_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = ensure_report_access(db.get(DamageReport, report_id), user)
    manage = can_manage_report(user, r)
    task = active_task(db, r.id) if manage else None
    return report_detail(r, can_manage=manage, active_task_id=task.id if task else None)


# ------------------------------------------------------------------ review workflow

@router.post("/{report_id}/status", response_model=ReportDetail)
def set_status(report_id: int, body: StatusChangeIn, request: Request,
               user: User = Depends(require(Perm.REPORTS_REVIEW)), db: Session = Depends(get_db)):
    r = _managed_report(db, report_id, user)
    if body.status not in MANUAL_STATUSES:
        raise bad_request("Use maintenance tasks to move reports to assigned / in progress / repaired",
                          code="status_managed_by_tasks")
    if body.status == ReportStatus.REJECTED and not body.note:
        raise bad_request("A note is required when rejecting a report", code="note_required")
    old = r.status
    change_status(db, r, body.status, user, body.note)
    if body.note:
        r.reviewer_notes = body.note
    audit(db, "report.status", "report", r.id, actor=user, request=request,
          details={"from": old, "to": body.status, "note": body.note})
    db.commit()
    db.refresh(r)
    return report_detail(r, can_manage=True, active_task_id=None)


@router.patch("/{report_id}/department", response_model=Message)
def reassign_department(report_id: int, body: ReportAssignIn, request: Request,
                        user: User = Depends(require(Perm.REPORTS_REVIEW)), db: Session = Depends(get_db)):
    r = _managed_report(db, report_id, user)
    dept = db.get(Department, body.department_id)
    if dept is None:
        raise not_found("Department")
    old = r.department_id
    r.department_id, r.city_id = dept.id, dept.city_id
    audit(db, "report.reassign", "report", r.id, actor=user, request=request,
          details={"from": old, "to": dept.id})
    db.commit()
    return Message(message=f"Report moved to {dept.name}")


@router.post("/{report_id}/reprocess", response_model=Message)
def reprocess(report_id: int, request: Request, background: BackgroundTasks,
              user: User = Depends(require(Perm.REPORTS_REVIEW)), db: Session = Depends(get_db)):
    r = _managed_report(db, report_id, user)
    if r.status not in (ReportStatus.UNDER_REVIEW, ReportStatus.SUBMITTED):
        raise bad_request("Only reports awaiting review can be re-analysed", code="invalid_state")
    if r.status == ReportStatus.UNDER_REVIEW:
        change_status(db, r, ReportStatus.SUBMITTED, user, "Re-analysis requested", enforce=False,
                      notify_reporter=False)
    audit(db, "report.reprocess", "report", r.id, actor=user, request=request)
    db.commit()
    background.add_task(process_report_ai, r.id, None)
    return Message(message="AI re-analysis queued")


@router.post("/{report_id}/detections/{detection_id}/verify", response_model=ReportDetail)
def verify_detection(report_id: int, detection_id: int, body: DetectionVerifyIn, request: Request,
                     user: User = Depends(require(Perm.DETECTIONS_VERIFY)), db: Session = Depends(get_db)):
    r = _managed_report(db, report_id, user)
    det = db.get(DamageDetection, detection_id)
    if det is None or det.report_id != r.id:
        raise not_found("Detection")
    details = {"verified": body.verified}
    if body.category_code and body.category_code != det.category.code:
        cat = db.scalars(select(DamageCategory).where(DamageCategory.code == body.category_code)).first()
        if cat is None:
            raise bad_request("Unknown category", code="unknown_category")
        details["relabel"] = {"from": det.category.code, "to": cat.code}
        det.category_id = cat.id
    det.verified = body.verified
    det.verified_by_id = user.id
    db.flush()
    db.expire(det, ["category"])
    recompute_assessment(db, r)
    audit(db, "detection.verify", "detection", det.id, actor=user, request=request, details=details)
    db.commit()
    db.refresh(r)
    return report_detail(r, can_manage=True, active_task_id=None)


@router.post("/{report_id}/detections", response_model=ReportDetail, status_code=201,
             summary="Add a manual annotation (used for corrections and training data)")
def add_manual_detection(report_id: int, body: ManualDetectionIn, request: Request,
                         user: User = Depends(require(Perm.DETECTIONS_VERIFY)), db: Session = Depends(get_db)):
    r = _managed_report(db, report_id, user)
    media = db.get(ReportMedia, body.media_id)
    if media is None or media.report_id != r.id or media.kind not in ("image", "frame"):
        raise bad_request("media_id must be an original image or video frame of this report")
    cat = db.scalars(select(DamageCategory).where(DamageCategory.code == body.category_code)).first()
    if cat is None:
        raise bad_request("Unknown category", code="unknown_category")
    x1, y1, x2, y2 = body.box
    w, h = media.width or 1, media.height or 1
    if not (0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h):
        raise bad_request("Box must lie inside the image", {"width": w, "height": h})
    db.add(DamageDetection(report_id=r.id, media_id=media.id, category_id=cat.id, raw_label=cat.code,
                           confidence=1.0, x1=x1, y1=y1, x2=x2, y2=y2, area_ratio=(x2 - x1) * (y2 - y1) / (w * h),
                           source=DetectionSource.MANUAL, verified=True, verified_by_id=user.id))
    recompute_assessment(db, r)
    audit(db, "detection.manual_add", "report", r.id, actor=user, request=request, details=body.model_dump())
    db.commit()
    db.refresh(r)
    return report_detail(r, can_manage=True, active_task_id=None)


@router.get("/{report_id}/duplicates", response_model=list[DuplicateOut])
def list_duplicates(report_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = ensure_report_access(db.get(DamageReport, report_id), user)
    out = []
    for d in db.scalars(select(DuplicateReport).where(DuplicateReport.report_id == r.id)
                        .order_by(DuplicateReport.score.desc())):
        other = db.get(DamageReport, d.duplicate_of_id)
        out.append(DuplicateOut(id=d.id, report_id=d.report_id, duplicate_of_id=d.duplicate_of_id,
                                duplicate_of_reference=other.reference, duplicate_of_status=other.status,
                                score=d.score, distance_m=d.distance_m, hash_distance=d.hash_distance,
                                reasons=d.reasons, status=d.status, created_at=d.created_at))
    return out


@router.post("/{report_id}/duplicates/{dup_id}", response_model=Message)
def resolve_duplicate(report_id: int, dup_id: int, body: DuplicateActionIn, request: Request,
                      user: User = Depends(require(Perm.REPORTS_REVIEW)), db: Session = Depends(get_db)):
    r = _managed_report(db, report_id, user)
    d = db.get(DuplicateReport, dup_id)
    if d is None or d.report_id != r.id:
        raise not_found("Duplicate suggestion")
    if d.status != "suggested":
        raise bad_request("Suggestion already resolved")
    d.status = "confirmed" if body.action == "confirm" else "dismissed"
    d.reviewed_by_id = user.id
    if body.action == "confirm":
        original = db.get(DamageReport, d.duplicate_of_id)
        r.duplicate_of_id = original.id
        if r.status != ReportStatus.REJECTED:
            change_status(db, r, ReportStatus.REJECTED, user, f"Duplicate of {original.reference}", enforce=False)
    audit(db, f"duplicate.{body.action}", "report", r.id, actor=user, request=request,
          details={"duplicate_of": d.duplicate_of_id})
    db.commit()
    return Message(message=f"Duplicate {d.status}")


@router.get("/{report_id}/public", response_model=ReportListItem,
            summary="Minimal public view used by the nearby-damage map")
def public_report(report_id: int, _: User | None = Depends(get_optional_user), db: Session = Depends(get_db)):
    r = _get_report(db, report_id)
    item = report_list_item(r)
    item.thumbnail_url = None  # citizens' photos are not public
    return item
