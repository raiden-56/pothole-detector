"""Geospatial queries. Uses PostGIS (ST_DWithin / ST_Distance on geography) on PostgreSQL and a
bounding-box + haversine fallback on SQLite (used only for local tests)."""
from __future__ import annotations

import math
from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.session import is_postgres
from app.models import City, Department, ReportLocation

EARTH_R = 6_371_008.8


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(math.sqrt(a))


def bbox_for_radius(lat: float, lon: float, radius_m: float) -> tuple[float, float, float, float]:
    dlat = math.degrees(radius_m / EARTH_R)
    dlon = math.degrees(radius_m / (EARTH_R * max(math.cos(math.radians(lat)), 1e-6)))
    return lat - dlat, lat + dlat, lon - dlon, lon + dlon


def reports_within(db: Session, lat: float, lon: float, radius_m: float, *, since: datetime | None = None,
                   exclude_report_id: int | None = None, limit: int = 200) -> list[tuple[int, float]]:
    """Return [(report_id, distance_m)] ordered by distance."""
    if is_postgres(db):
        sql = """
            SELECT rl.report_id, ST_Distance(rl.geom, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography) AS d
            FROM report_locations rl JOIN damage_reports r ON r.id = rl.report_id
            WHERE ST_DWithin(rl.geom, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography, :radius)
              AND (CAST(:since AS timestamptz) IS NULL OR r.created_at >= CAST(:since AS timestamptz))
              AND (CAST(:exclude AS integer) IS NULL OR rl.report_id <> CAST(:exclude AS integer))
            ORDER BY d LIMIT :limit
        """
        rows = db.execute(text(sql), {"lat": lat, "lon": lon, "radius": radius_m, "since": since,
                                      "exclude": exclude_report_id, "limit": limit}).all()
        return [(int(r[0]), float(r[1])) for r in rows]

    from app.models import DamageReport

    lat_min, lat_max, lon_min, lon_max = bbox_for_radius(lat, lon, radius_m)
    q = (select(ReportLocation.report_id, ReportLocation.latitude, ReportLocation.longitude)
         .join(DamageReport, DamageReport.id == ReportLocation.report_id)
         .where(ReportLocation.latitude.between(lat_min, lat_max),
                ReportLocation.longitude.between(lon_min, lon_max)))
    if since is not None:
        q = q.where(DamageReport.created_at >= since)
    if exclude_report_id is not None:
        q = q.where(ReportLocation.report_id != exclude_report_id)
    out = []
    for rid, rlat, rlon in db.execute(q).all():
        d = haversine_m(lat, lon, rlat, rlon)
        if d <= radius_m:
            out.append((rid, d))
    out.sort(key=lambda x: x[1])
    return out[:limit]


def nearest_road_id(db: Session, lat: float, lon: float, max_m: float = 30.0) -> int | None:
    """Snap a point to the nearest imported road segment (PostGIS only)."""
    if not is_postgres(db):
        return None
    row = db.execute(text("""
        SELECT id FROM roads
        WHERE geom IS NOT NULL
          AND ST_DWithin(geom, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography, :m)
        ORDER BY ST_Distance(geom, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography) LIMIT 1
    """), {"lat": lat, "lon": lon, "m": max_m}).first()
    return int(row[0]) if row else None


def route_to_city_department(db: Session, lat: float, lon: float) -> tuple[int | None, int | None]:
    """Pick the closest active city whose service radius contains the point, then its first department."""
    best: tuple[float, City] | None = None
    for city in db.scalars(select(City).where(City.is_active.is_(True))):
        d = haversine_m(lat, lon, city.center_lat, city.center_lon)
        if d <= city.radius_km * 1000 and (best is None or d < best[0]):
            best = (d, city)
    if best is None:
        return None, None
    dept = db.scalars(select(Department).where(Department.city_id == best[1].id, Department.is_active.is_(True))
                      .order_by(Department.id)).first()
    return best[1].id, dept.id if dept else None


def set_road_geometry(db: Session, road_id: int, wkt_linestring: str) -> None:
    if is_postgres(db):
        db.execute(text("UPDATE roads SET geom = ST_GeogFromText(:wkt), "
                        "length_m = ST_Length(ST_GeogFromText(:wkt)) WHERE id = :id"),
                   {"wkt": f"SRID=4326;{wkt_linestring}", "id": road_id})
