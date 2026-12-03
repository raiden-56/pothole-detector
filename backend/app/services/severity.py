"""Configurable, explainable severity engine.

Severity is an *inspection-priority estimate* derived from what the camera saw. It is not a
physical measurement: box area in pixels does not give real-world area or depth.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.core.constants import Severity


@dataclass
class DetectionInput:
    category_code: str
    category_name: str
    category_weight: float
    confidence: float
    area_ratio: float
    visual: dict | None = None


@dataclass
class SeverityResult:
    level: str | None
    score: float | None
    explanation: dict = field(default_factory=dict)


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def assess(detections: list[DetectionInput], config: dict) -> SeverityResult:
    min_conf = float(config.get("min_confidence", 0.25))
    large = float(config.get("large_area_ratio", 0.10)) or 0.10
    visual_w = float(config.get("visual_weight", 0.2))
    count_bonus = float(config.get("count_bonus", 4.0))
    bonus_cap = float(config.get("count_bonus_cap", 15.0))
    thresholds = config.get("thresholds", {})
    t_crit = float(thresholds.get("critical", 75))
    t_high = float(thresholds.get("high", 55))
    t_med = float(thresholds.get("medium", 30))
    overrides: dict = config.get("category_weights", {}) or {}

    considered = [d for d in detections if d.confidence >= min_conf]
    ignored = len(detections) - len(considered)
    if not considered:
        return SeverityResult(
            level=None,
            score=None,
            explanation={
                "summary": "No damage detected above the confidence threshold; severity needs manual review.",
                "min_confidence": min_conf,
                "ignored_low_confidence": ignored,
                "factors": [],
            },
        )

    factors = []
    for d in considered:
        weight = float(overrides.get(d.category_code, d.category_weight))
        area_factor = _clamp(d.area_ratio / large, 0.0, 1.0)
        vis = d.visual or {}
        visual_signal = _clamp((float(vis.get("edge_density", 0.0)) + float(vis.get("dark_ratio", 0.0))) / 2, 0, 1)
        visual_factor = 1.0 + visual_w * visual_signal
        score = 100.0 * weight * (0.5 + 0.5 * area_factor) * d.confidence * visual_factor
        factors.append({
            "category": d.category_code,
            "category_name": d.category_name,
            "confidence": round(d.confidence, 3),
            "category_weight": round(weight, 3),
            "area_ratio": round(d.area_ratio, 4),
            "area_factor": round(area_factor, 3),
            "visual_factor": round(visual_factor, 3),
            "score": round(_clamp(score, 0, 100), 1),
        })

    factors.sort(key=lambda f: f["score"], reverse=True)
    top = factors[0]["score"]
    bonus = min(bonus_cap, count_bonus * (len(factors) - 1))
    total = round(_clamp(top + bonus, 0, 100), 1)

    if total >= t_crit:
        level = Severity.CRITICAL
    elif total >= t_high:
        level = Severity.HIGH
    elif total >= t_med:
        level = Severity.MEDIUM
    else:
        level = Severity.LOW

    top_f = factors[0]
    reasons = [
        f"Highest-scoring damage: {top_f['category_name']} (weight {top_f['category_weight']}, "
        f"confidence {top_f['confidence']:.0%}, covers {top_f['area_ratio']:.1%} of the image) "
        f"→ {top_f['score']} points.",
    ]
    if bonus:
        reasons.append(f"{len(factors)} damages detected → +{bonus:g} count bonus.")
    if ignored:
        reasons.append(f"{ignored} detection(s) below {min_conf:.0%} confidence were ignored.")
    reasons.append(
        f"Total {total} → {level.value} (critical ≥ {t_crit:g}, high ≥ {t_high:g}, medium ≥ {t_med:g})."
    )
    return SeverityResult(
        level=level.value,
        score=total,
        explanation={
            "summary": " ".join(reasons),
            "reasons": reasons,
            "top_score": top,
            "count_bonus": bonus,
            "total": total,
            "thresholds": {"critical": t_crit, "high": t_high, "medium": t_med},
            "min_confidence": min_conf,
            "ignored_low_confidence": ignored,
            "factors": factors,
            "disclaimer": "Inspection-priority estimate from image evidence, not a physical measurement.",
        },
    )
