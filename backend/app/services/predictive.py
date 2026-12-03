"""Predictive maintenance — transparent heuristics over historical reports.

This is *not* a trained forecasting model and makes no accuracy claims. It groups history by road
(or ~110 m grid cell when no road is matched) and computes repeat damage, a monthly trend slope
(only with enough history) and an inspection-priority rank.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import ReportStatus, TaskStatus
from app.db.base import as_utc, utcnow
from app.models import DamageReport, MaintenanceTask, Road
from app.services.geo import haversine_m

SEV_W = {"critical": 4.0, "high": 3.0, "medium": 2.0, "low": 1.0, None: 1.0}
MIN_MONTHS_FOR_TREND = 6
MIN_REPORTS_FOR_TREND = 5


def _cell(lat: float, lon: float) -> str:
    return f"{round(lat, 3):.3f},{round(lon, 3):.3f}"


def analyse(db: Session, *, department_id: int | None = None, city_id: int | None = None,
            include_demo: bool = False, months: int = 24, limit: int = 25) -> dict:
    since = utcnow() - timedelta(days=30 * months)
    q = select(DamageReport).where(DamageReport.created_at >= since, DamageReport.status != ReportStatus.REJECTED)
    if department_id is not None:
        q = q.where(DamageReport.department_id == department_id)
    if city_id is not None:
        q = q.where(DamageReport.city_id == city_id)
    if not include_demo:
        q = q.where(DamageReport.is_demo.is_(False))
    reports = [r for r in db.scalars(q) if r.location is not None]

    repaired_at: dict[int, object] = {
        rid: as_utc(v) for rid, v in db.execute(
            select(MaintenanceTask.report_id, MaintenanceTask.verified_at)
            .where(MaintenanceTask.status == TaskStatus.VERIFIED)).all()}
    road_names = {rid: name for rid, name in db.execute(select(Road.id, Road.name)).all()}

    groups: dict[str, list[DamageReport]] = defaultdict(list)
    for r in reports:
        key = f"road:{r.road_id}" if r.road_id else f"cell:{_cell(r.location.latitude, r.location.longitude)}"
        groups[key].append(r)

    now = utcnow()
    first = min((as_utc(r.created_at) for r in reports), default=None)
    history_months = ((now - first).days / 30.0) if first else 0.0
    trend_ok = history_months >= MIN_MONTHS_FOR_TREND

    hotspots = []
    for key, items in groups.items():
        items.sort(key=lambda r: r.created_at)
        repeat = 0
        repaired = [(r, repaired_at[r.id]) for r in items if r.id in repaired_at and repaired_at[r.id]]
        for r in items:
            created = as_utc(r.created_at)
            for rr, when in repaired:
                if rr.id != r.id and when < created and haversine_m(
                        r.location.latitude, r.location.longitude, rr.location.latitude,
                        rr.location.longitude) <= 50:
                    repeat += 1
                    break
        recency = sum(SEV_W.get(r.severity, 1.0) * np.exp(-(now - as_utc(r.created_at)).days / 90.0) for r in items)
        open_items = [r for r in items if r.status not in (ReportStatus.REPAIRED, ReportStatus.REJECTED)]
        priority = recency + 1.5 * repeat + 0.5 * len(open_items)

        slope = None
        if trend_ok and len(items) >= MIN_REPORTS_FOR_TREND:
            month_idx = [int((as_utc(r.created_at) - as_utc(items[0].created_at)).days // 30) for r in items]
            counts = np.bincount(month_idx)
            if len(counts) >= 3:
                slope = float(np.polyfit(np.arange(len(counts)), counts, 1)[0])

        lat = float(np.mean([r.location.latitude for r in items]))
        lon = float(np.mean([r.location.longitude for r in items]))
        if key.startswith("road:"):
            label = road_names.get(int(key[5:]), key)
        else:
            label = f"Area near {lat:.4f}, {lon:.4f}"
        recommendation = (
            "Recurring damage after repair — inspect drainage/sub-base and consider resurfacing." if repeat
            else "Multiple open reports — schedule a combined inspection." if len(open_items) >= 3
            else "Monitor during routine inspection.")
        hotspots.append({
            "key": key, "label": label, "latitude": lat, "longitude": lon, "reports": len(items),
            "open": len(open_items), "repeat_after_repair": repeat, "trend_per_month": None if slope is None
            else round(slope, 3), "priority_score": round(float(priority), 2), "recommendation": recommendation,
            "last_reported": as_utc(items[-1].created_at).isoformat(),
        })

    hotspots.sort(key=lambda h: h["priority_score"], reverse=True)
    return {
        "method": "heuristic",
        "description": "Ranks locations by severity-weighted recent reports (90-day decay), repeat damage within "
                       "50 m after a verified repair, and open report count. Not a trained forecasting model.",
        "data_sufficiency": {
            "reports_analysed": len(reports),
            "history_months": round(history_months, 1),
            "trend_available": trend_ok,
            "note": None if trend_ok else f"Trend slopes need at least {MIN_MONTHS_FOR_TREND} months of history.",
        },
        "hotspots": hotspots[:limit],
    }
