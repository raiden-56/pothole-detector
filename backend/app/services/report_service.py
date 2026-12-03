"""Report creation, status workflow and the AI processing pipeline."""
from __future__ import annotations

import base64
import logging
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import (
    ALLOWED_TRANSITIONS,
    DetectionMode,
    DetectionSource,
    MediaKind,
    ReportStatus,
    Severity,
)
from app.core.errors import AppError, bad_request
from app.core.security import hash_ip, hash_token, new_tracking_token
from app.db.base import utcnow
from app.db.session import SessionLocal
from app.models import (
    DamageCategory,
    DamageDetection,
    DamageReport,
    ReportLocation,
    ReportMedia,
    ReportStatusHistory,
    User,
)
from app.services import severity as severity_engine
from app.services.ai_client import AIServiceError, get_ai_client
from app.services.config_service import get_config
from app.services.duplicates import find_duplicates
from app.services.geo import nearest_road_id, route_to_city_department
from app.services.media import ValidatedFile, phash_hex, validate_upload
from app.services.notifications import STATUS_MESSAGES, notify, notify_department_admins
from app.services.storage import get_storage
from app.services.summary import add_llm_narrative, build_summary

log = logging.getLogger("smartroad.reports")


# ---------------------------------------------------------------- categories

def category_lookup(db: Session) -> dict[str, DamageCategory]:
    """Map lower-cased model labels / codes / names → category."""
    out: dict[str, DamageCategory] = {}
    for cat in db.scalars(select(DamageCategory).where(DamageCategory.is_active.is_(True))):
        for key in [cat.code, cat.name, *(cat.model_aliases or [])]:
            out[str(key).strip().lower()] = cat
            out[str(key).strip().lower().replace(" ", "_")] = cat
    return out


# ---------------------------------------------------------------- status workflow

def change_status(db: Session, report: DamageReport, to_status: str, actor: User | None, note: str | None = None,
                  *, enforce: bool = True, notify_reporter: bool = True) -> None:
    current = report.status
    if current == to_status:
        return
    if enforce and to_status not in ALLOWED_TRANSITIONS.get(current, set()):
        raise bad_request(f"Cannot change status from '{current}' to '{to_status}'",
                          {"allowed": sorted(ALLOWED_TRANSITIONS.get(current, set()))}, code="invalid_transition")
    report.status = to_status
    report.updated_at = utcnow()
    db.add(ReportStatusHistory(report_id=report.id, from_status=current, to_status=to_status,
                               changed_by_id=actor.id if actor else None, note=note))
    if to_status == ReportStatus.VERIFIED and actor:
        report.verified_by_id = actor.id
        report.verified_at = utcnow()
    if notify_reporter and report.reporter_id and to_status in STATUS_MESSAGES:
        body = STATUS_MESSAGES[to_status] + (f" Note: {note}" if note else "")
        notify(db, report.reporter_id, f"Report {report.reference}: {to_status.replace('_', ' ')}", body,
               kind="status", report_id=report.id)


# ---------------------------------------------------------------- creation

def create_report(db: Session, *, files: list[tuple[str, bytes]], latitude: float | None, longitude: float | None,
                  accuracy_m: float | None, location_source: str, description: str | None, source: str,
                  captured_at: datetime | None, reporter: User | None, ip: str | None,
                  gps_track: list[dict] | None = None, max_files: int = 5) -> tuple[DamageReport, str | None]:
    if not files:
        raise bad_request("Attach at least one image or video", code="no_files")
    if len(files) > max_files:
        raise bad_request(f"At most {max_files} files per report", code="too_many_files")

    validated: list[ValidatedFile] = [validate_upload(data) for _, data in files]
    videos = [v for v in validated if v.kind == "video"]
    if videos and len(validated) > 1:
        raise bad_request("Upload a single video per report (images can be combined)", code="mixed_media")

    if latitude is None or longitude is None:
        exif = next((v.exif_gps for v in validated if v.exif_gps), None)
        if exif:
            latitude, longitude, location_source = exif[0], exif[1], "exif"
        elif gps_track:
            latitude, longitude, location_source = gps_track[0]["lat"], gps_track[0]["lon"], "video"
    if latitude is None or longitude is None:
        raise bad_request("Location is required: allow GPS, pick a point on the map, or upload a geotagged photo",
                          code="location_required")
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise bad_request("Invalid coordinates", code="invalid_location")

    anonymous = reporter is None
    tracking_token = new_tracking_token() if anonymous else None
    city_id, dept_id = route_to_city_department(db, latitude, longitude)

    report = DamageReport(
        reference=f"TMP-{uuid.uuid4().hex[:12]}",
        reporter_id=reporter.id if reporter else None,
        is_anonymous=anonymous,
        anon_tracking_hash=hash_token(tracking_token) if tracking_token else None,
        reporter_ip_hash=hash_ip(ip),
        description=(description or "").strip()[:2000] or None,
        source="video" if videos else source,
        status=ReportStatus.SUBMITTED,
        city_id=city_id,
        department_id=dept_id,
        road_id=nearest_road_id(db, latitude, longitude),
    )
    db.add(report)
    db.flush()
    report.reference = f"SR-{utcnow().year}-{report.id:06d}"
    db.add(ReportLocation(report_id=report.id, latitude=latitude, longitude=longitude, accuracy_m=accuracy_m,
                          source=location_source,
                          captured_at=captured_at or next((v.exif_time for v in validated if v.exif_time), None)))
    storage = get_storage()
    for v in validated:
        key = f"reports/{report.id}/{uuid.uuid4().hex}.{v.ext}"
        storage.save(key, v.data, v.content_type)
        db.add(ReportMedia(report_id=report.id, kind=v.kind, storage_key=key, content_type=v.content_type,
                           size_bytes=len(v.data), width=v.width, height=v.height, sha256=v.sha256, phash=v.phash,
                           uploaded_by_id=reporter.id if reporter else None))
    db.add(ReportStatusHistory(report_id=report.id, from_status=None, to_status=ReportStatus.SUBMITTED,
                               changed_by_id=reporter.id if reporter else None,
                               note="Submitted anonymously" if anonymous else None))
    if reporter:
        notify(db, reporter.id, f"Report {report.reference} received",
               "We are analysing your media. You will be notified about every status change.", kind="status",
               report_id=report.id)
    db.commit()
    db.refresh(report)
    return report, tracking_token


# ---------------------------------------------------------------- AI pipeline

def _save_b64_image(db: Session, report: DamageReport, b64: str, kind: str, parent_id: int | None,
                    frame_index: int | None = None, timestamp_s: float | None = None) -> ReportMedia:
    import io

    from PIL import Image

    data = base64.b64decode(b64)
    key = f"reports/{report.id}/{kind}-{uuid.uuid4().hex[:10]}.jpg"
    get_storage().save(key, data, "image/jpeg")
    with Image.open(io.BytesIO(data)) as img:
        w, h, ph = img.width, img.height, phash_hex(img)
    media = ReportMedia(report_id=report.id, kind=kind, storage_key=key, content_type="image/jpeg",
                        size_bytes=len(data), width=w, height=h, phash=ph, parent_media_id=parent_id,
                        frame_index=frame_index, timestamp_s=timestamp_s)
    db.add(media)
    db.flush()
    return media


def _add_detection(db: Session, report: DamageReport, cats: dict[str, DamageCategory], det: dict,
                   media_id: int | None, unknown: set[str], **extra) -> bool:
    label = str(det.get("label", "")).strip()
    cat = cats.get(label.lower()) or cats.get(label.lower().replace(" ", "_"))
    if cat is None:
        unknown.add(label)
        return False
    x1, y1, x2, y2 = (float(v) for v in det["box"])
    db.add(DamageDetection(report_id=report.id, media_id=media_id, category_id=cat.id, raw_label=label,
                           confidence=float(det["confidence"]), x1=x1, y1=y1, x2=x2, y2=y2,
                           area_ratio=float(det.get("area_ratio", 0.0)), visual=det.get("visual"),
                           source=DetectionSource.MODEL, **extra))
    return True


def recompute_assessment(db: Session, report: DamageReport) -> None:
    """(Re)compute severity + summary from current, non-rejected detections."""
    db.flush()
    db.refresh(report, attribute_names=["detections"])
    dets = [d for d in report.detections if d.verified is not False]
    cfg = get_config(db, "severity")
    result = severity_engine.assess(
        [severity_engine.DetectionInput(d.category.code, d.category.name, d.category.severity_weight, d.confidence,
                                        d.area_ratio, d.visual) for d in dets], cfg)
    report.severity = result.level
    report.severity_score = result.score
    explanation = result.explanation
    if not dets and report.detection_mode in (DetectionMode.DEMO, DetectionMode.UNAVAILABLE):
        why = "no trained model is configured (AI demo mode)" if report.detection_mode == DetectionMode.DEMO \
            else "the AI service was unavailable"
        explanation = {**explanation, "summary": f"Not assessed: {why}. A reviewer must assess the photos."}
    report.severity_explanation = explanation
    loc = report.location
    summary = build_summary(
        detections=[{"category": d.category.code, "category_name": d.category.name, "confidence": d.confidence}
                    for d in dets if d.confidence >= float(cfg.get("min_confidence", 0.25))],
        severity=result.level, severity_score=result.score,
        latitude=loc.latitude if loc else None, longitude=loc.longitude if loc else None,
        address=loc.address if loc else None, mode=report.detection_mode, source=report.source)
    report.ai_summary = add_llm_narrative(summary)


def process_report_ai(report_id: int, gps_track: list[dict] | None = None) -> None:
    """Background task. Opens its own DB session."""
    db = SessionLocal()
    try:
        report = db.get(DamageReport, report_id)
        if report is None:
            return
        change_status(db, report, ReportStatus.AI_PROCESSING, None, "Automatic AI analysis started",
                      notify_reporter=False)
        db.commit()
        _run_ai(db, report, gps_track)
        recompute_assessment(db, report)
        find_duplicates(db, report)
        change_status(db, report, ReportStatus.UNDER_REVIEW, None,
                      f"AI analysis finished ({report.detection_mode})", notify_reporter=False)
        if report.reporter_id:
            notify(db, report.reporter_id, f"Report {report.reference}: analysis ready",
                   (report.ai_summary or {}).get("text", ""), kind="ai_result", report_id=report.id)
        if report.severity in (Severity.CRITICAL, Severity.HIGH):
            notify_department_admins(db, report.department_id, f"{report.severity.upper()} damage reported",
                                     f"{report.reference}: {(report.ai_summary or {}).get('headline', '')}",
                                     kind="alert", report_id=report.id)
        db.commit()
    except Exception:  # noqa: BLE001 - keep the report reviewable whatever happens
        log.exception("AI processing failed", extra={"report_id": report_id})
        db.rollback()
        report = db.get(DamageReport, report_id)
        if report is not None:
            report.detection_mode = DetectionMode.UNAVAILABLE
            report.ai_message = "AI processing failed; manual review required."
            if report.status in (ReportStatus.SUBMITTED, ReportStatus.AI_PROCESSING):
                change_status(db, report, ReportStatus.UNDER_REVIEW, None, "AI processing failed",
                              enforce=False, notify_reporter=False)
            db.commit()
    finally:
        db.close()


def _run_ai(db: Session, report: DamageReport, gps_track: list[dict] | None) -> None:
    client = get_ai_client()
    storage = get_storage()
    cats = category_lookup(db)
    unknown: set[str] = set()
    modes: list[str] = []
    messages: list[str] = []
    model_version = None

    # Remove previous model output when re-processing
    for d in list(report.detections):
        if d.source == DetectionSource.MODEL:
            db.delete(d)
    for m in list(report.media):
        if m.kind in (MediaKind.ANNOTATED, MediaKind.FRAME):
            db.delete(m)
    db.flush()

    originals = [m for m in report.media if m.kind in (MediaKind.IMAGE, MediaKind.VIDEO)]
    for media in originals:
        try:
            data = storage.read(media.storage_key)
            if media.kind == MediaKind.IMAGE:
                res = client.detect_image(data, media.storage_key.rsplit("/", 1)[-1])
                modes.append(res.get("mode", "demo"))
                model_version = _model_label(res) or model_version
                if res.get("message"):
                    messages.append(res["message"])
                if res.get("annotated_image_b64") and res.get("detections"):
                    _save_b64_image(db, report, res["annotated_image_b64"], MediaKind.ANNOTATED, media.id)
                for det in res.get("detections", []):
                    _add_detection(db, report, cats, det, media.id, unknown)
            else:
                res = client.detect_video(data, media.storage_key.rsplit("/", 1)[-1], gps_track)
                modes.append(res.get("mode", "demo"))
                model_version = _model_label(res) or model_version
                if res.get("message"):
                    messages.append(res["message"])
                frame_media: dict[int, int] = {}
                for kf in res.get("keyframes", []):
                    fm = _save_b64_image(db, report, kf["image_b64"], MediaKind.FRAME, media.id,
                                         kf.get("frame_index"), kf.get("timestamp_s"))
                    for tid in kf.get("track_ids", []):
                        frame_media[int(tid)] = fm.id
                for dmg in res.get("damages", []):
                    _add_detection(db, report, cats, dmg, frame_media.get(int(dmg.get("track_id", -1))), unknown,
                                   track_id=dmg.get("track_id"), frame_index=dmg.get("frame_index"),
                                   timestamp_s=dmg.get("timestamp_s"), latitude=dmg.get("latitude"),
                                   longitude=dmg.get("longitude"))
        except AIServiceError as exc:
            modes.append(DetectionMode.UNAVAILABLE)
            messages.append(str(exc))
            log.warning("AI service call failed", extra={"report_id": report.id, "error": str(exc)})

    if DetectionMode.MODEL in modes:
        report.detection_mode = DetectionMode.MODEL
    elif DetectionMode.DEMO in modes:
        report.detection_mode = DetectionMode.DEMO
    else:
        report.detection_mode = DetectionMode.UNAVAILABLE
    if unknown:
        messages.append(f"Ignored model classes with no matching category: {', '.join(sorted(unknown))}")
    report.ai_message = " | ".join(dict.fromkeys(messages))[:500] or None
    report.model_version = model_version


def _model_label(res: dict) -> str | None:
    m = res.get("model") or {}
    if res.get("mode") != DetectionMode.MODEL or not m.get("name"):
        return None
    return f"{m.get('name')}:{m.get('version', '?')}"


def ensure_report_access(report: DamageReport | None, user: User) -> DamageReport:
    from app.api.deps import can_read_report

    if report is None or not can_read_report(user, report):
        raise AppError(404, "not_found", "Report not found")
    return report
