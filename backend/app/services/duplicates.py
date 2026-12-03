"""Duplicate report detection: GPS proximity + perceptual hash similarity + category overlap.

Produces *suggestions* stored in `duplicate_reports`; an admin confirms or dismisses them.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import MediaKind, ReportStatus
from app.db.base import utcnow
from app.models import DamageReport, DuplicateReport
from app.services.config_service import get_config
from app.services.geo import reports_within
from app.services.media import hamming_hex


def _hashes(report: DamageReport) -> list[str]:
    return [m.phash for m in report.media if m.phash and m.kind in (MediaKind.IMAGE, MediaKind.FRAME)]


def _categories(report: DamageReport) -> set[str]:
    return {d.category.code for d in report.detections if d.verified is not False}


def score_pair(distance_m: float, radius_m: float, hash_dist: int | None, cats_a: set[str], cats_b: set[str],
               weights: dict) -> tuple[float, dict]:
    proximity = max(0.0, 1.0 - distance_m / radius_m) if radius_m > 0 else 0.0
    image_sim = None if hash_dist is None else max(0.0, 1.0 - hash_dist / 32.0)
    if cats_a or cats_b:
        cat_sim = len(cats_a & cats_b) / len(cats_a | cats_b) if (cats_a | cats_b) else 0.0
    else:
        cat_sim = None

    parts = {"distance": (proximity, weights.get("distance", 0.45)),
             "image": (image_sim, weights.get("image", 0.35)),
             "category": (cat_sim, weights.get("category", 0.20))}
    available = {k: v for k, v in parts.items() if v[0] is not None}
    total_w = sum(w for _, w in available.values()) or 1.0
    score = sum(v * w for v, w in available.values()) / total_w
    reasons = {
        "distance_m": round(distance_m, 1),
        "proximity": round(proximity, 3),
        "image_similarity": None if image_sim is None else round(image_sim, 3),
        "hash_distance": hash_dist,
        "category_overlap": None if cat_sim is None else round(cat_sim, 3),
        "shared_categories": sorted(cats_a & cats_b),
        "weights_used": {k: w for k, (_, w) in available.items()},
    }
    return round(score, 3), reasons


def find_duplicates(db: Session, report: DamageReport, persist: bool = True) -> list[DuplicateReport]:
    if report.location is None:
        return []
    cfg = get_config(db, "duplicates")
    radius = float(cfg.get("radius_m", 30.0))
    since = utcnow() - timedelta(days=int(cfg.get("window_days", 120)))
    threshold = float(cfg.get("suggest_threshold", 0.6))
    weights = cfg.get("weights", {})

    candidates = reports_within(db, report.location.latitude, report.location.longitude, radius, since=since,
                                exclude_report_id=report.id)
    if not candidates:
        return []
    ids = [rid for rid, _ in candidates]
    others = {r.id: r for r in db.scalars(select(DamageReport).where(DamageReport.id.in_(ids)))}
    my_hashes = _hashes(report)
    my_cats = _categories(report)
    existing = {d.duplicate_of_id for d in db.scalars(
        select(DuplicateReport).where(DuplicateReport.report_id == report.id))}

    out: list[DuplicateReport] = []
    for rid, dist in candidates:
        other = others.get(rid)
        if other is None or other.status == ReportStatus.REJECTED or other.is_demo != report.is_demo:
            continue
        # Only compare against older reports so the newer one is flagged as the duplicate.
        if other.created_at and report.created_at and other.created_at > report.created_at:
            continue
        hd = None
        oh = _hashes(other)
        if my_hashes and oh:
            hd = min(hamming_hex(a, b) for a in my_hashes for b in oh)
        score, reasons = score_pair(dist, radius, hd, my_cats, _categories(other), weights)
        near_identical = hd is not None and hd <= 6
        if score >= threshold or near_identical:
            if rid in existing:
                continue
            dup = DuplicateReport(report_id=report.id, duplicate_of_id=rid, score=score, distance_m=dist,
                                  hash_distance=hd, reasons={**reasons, "near_identical_image": near_identical})
            out.append(dup)
    out.sort(key=lambda d: d.score, reverse=True)
    if persist:
        db.add_all(out)
    return out
