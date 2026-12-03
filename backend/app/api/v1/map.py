from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, report_scope
from app.core.constants import OPEN_STATUSES, SEVERITY_ORDER, Perm, ReportStatus
from app.db.session import get_db, is_postgres
from app.models import DamageCategory, DamageDetection, DamageReport, ReportLocation, Road, User
from app.services.geo import reports_within

router = APIRouter(prefix="/map", tags=["map"])
SEV_WEIGHT = {"critical": 1.0, "high": 0.75, "medium": 0.5, "low": 0.25}


def _base(user: User, *, scope_all: bool, status: str | None, severity: str | None, category: str | None,
          date_from: datetime | None, date_to: datetime | None, include_demo: bool, bbox: str | None):
    stmt = select(DamageReport).join(ReportLocation)
    if scope_all:
        stmt = stmt.where(report_scope(user))
    if status:
        stmt = stmt.where(DamageReport.status.in_(status.split(",")))
    if severity:
        stmt = stmt.where(DamageReport.severity.in_(severity.split(",")))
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
    if bbox:
        min_lon, min_lat, max_lon, max_lat = (float(x) for x in bbox.split(","))
        stmt = stmt.where(ReportLocation.latitude.between(min_lat, max_lat),
                          ReportLocation.longitude.between(min_lon, max_lon))
    return stmt


def map_filters(status: str | None = None, severity: str | None = None, category: str | None = None,
                date_from: datetime | None = None, date_to: datetime | None = None, include_demo: bool = False,
                bbox: str | None = Query(None, pattern=r"^-?[\d.]+,-?[\d.]+,-?[\d.]+,-?[\d.]+$")) -> dict:
    return locals()


def _feature(r: DamageReport) -> dict:
    dets = [d for d in r.detections if d.verified is not False]
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [r.location.longitude, r.location.latitude]},
        "properties": {
            "id": r.id, "reference": r.reference, "status": r.status, "severity": r.severity,
            "severity_score": r.severity_score, "detection_mode": r.detection_mode, "is_demo": r.is_demo,
            "categories": sorted({d.category.code for d in dets}), "detection_count": len(dets),
            "created_at": r.created_at.isoformat(),
        },
    }


@router.get("/reports", summary="GeoJSON of reports visible to the user (admins: their department)")
def map_reports(filters: dict = Depends(map_filters), limit: int = Query(2000, le=5000),
                user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stmt = _base(user, scope_all=True, **filters).order_by(DamageReport.created_at.desc()).limit(limit)
    return {"type": "FeatureCollection", "features": [_feature(r) for r in db.scalars(stmt).unique()]}


@router.get("/heatmap", summary="[lat, lon, weight] points weighted by severity")
def heatmap(filters: dict = Depends(map_filters), user: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    stmt = (_base(user, scope_all=True, **filters)
            .with_only_columns(ReportLocation.latitude, ReportLocation.longitude, DamageReport.severity)
            .limit(20_000))
    return {"points": [[lat, lon, SEV_WEIGHT.get(sev, 0.3)] for lat, lon, sev in db.execute(stmt).all()]}


@router.get("/nearby", summary="Open damage near a point (PostGIS ST_DWithin) — visible to all signed-in users")
def nearby(lat: float = Query(..., ge=-90, le=90), lon: float = Query(..., ge=-180, le=180),
           radius_m: float = Query(1000, gt=0, le=10_000), include_demo: bool = False,
           _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    hits = reports_within(db, lat, lon, radius_m, limit=300)
    if not hits:
        return {"type": "FeatureCollection", "features": []}
    dist = dict(hits)
    stmt = select(DamageReport).where(DamageReport.id.in_(list(dist)),
                                      DamageReport.status.in_(OPEN_STATUSES | {ReportStatus.REPAIRED}))
    if not include_demo:
        stmt = stmt.where(DamageReport.is_demo.is_(False))
    feats = []
    for r in db.scalars(stmt).unique():
        f = _feature(r)
        f["properties"]["distance_m"] = round(dist[r.id], 1)
        feats.append(f)
    feats.sort(key=lambda f: f["properties"]["distance_m"])
    return {"type": "FeatureCollection", "features": feats}


@router.get("/roads", summary="Road-level damage statistics")
def road_stats(include_demo: bool = False, limit: int = Query(50, le=500), user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    q = (select(Road.id, Road.name, Road.road_type, Road.length_m, DamageReport.status, DamageReport.severity,
                func.count(DamageReport.id))
         .join(DamageReport, DamageReport.road_id == Road.id)
         .where(report_scope(user) if user.has(Perm.REPORTS_READ_ALL) else DamageReport.id.is_(None))
         .group_by(Road.id, Road.name, Road.road_type, Road.length_m, DamageReport.status, DamageReport.severity))
    if not include_demo:
        q = q.where(DamageReport.is_demo.is_(False))
    roads: dict[int, dict] = {}
    for rid, name, rtype, length, status, sev, n in db.execute(q).all():
        row = roads.setdefault(rid, {"road_id": rid, "name": name, "road_type": rtype, "length_m": length,
                                     "total": 0, "open": 0, "repaired": 0, "worst_severity": None})
        row["total"] += n
        if status in OPEN_STATUSES:
            row["open"] += n
            if sev and SEVERITY_ORDER.get(sev, 0) > SEVERITY_ORDER.get(row["worst_severity"], 0):
                row["worst_severity"] = sev
        if status == ReportStatus.REPAIRED:
            row["repaired"] += n
    out = sorted(roads.values(), key=lambda r: (r["open"], r["total"]), reverse=True)[:limit]
    for row in out:
        row["open_per_km"] = round(row["open"] / (row["length_m"] / 1000), 2) if row["length_m"] else None
    geometries = {}
    if out and is_postgres(db):
        ids = [r["road_id"] for r in out]
        for rid, gj in db.execute(text("SELECT id, ST_AsGeoJSON(geom) FROM roads WHERE id = ANY(:ids)"),
                                  {"ids": ids}).all():
            geometries[rid] = gj
    for row in out:
        row["geometry"] = geometries.get(row["road_id"])
    return {"roads": out, "postgis": is_postgres(db)}
