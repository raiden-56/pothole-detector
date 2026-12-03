"""AI inspection summary.

The structured, deterministic rule-based summary is always produced. If an OpenAI-compatible
endpoint is configured (e.g. a local Ollama server — no paid API required), it is asked only to
phrase a short narrative from the structured facts; failures fall back silently.
"""
from __future__ import annotations

import logging
from collections import Counter

import httpx

from app.core.config import settings
from app.core.constants import DetectionMode, Severity

log = logging.getLogger("smartroad.summary")

ACTIONS = {
    Severity.CRITICAL: ("Inspect within 24 hours", "Barricade / warn traffic and schedule emergency repair."),
    Severity.HIGH: ("Inspect within 3 days", "Schedule repair in the next maintenance cycle."),
    Severity.MEDIUM: ("Inspect within 2 weeks", "Add to planned maintenance; monitor for growth."),
    Severity.LOW: ("Routine inspection", "Monitor during routine surveys; preventive sealing if cracks spread."),
}


def build_summary(*, detections: list[dict], severity: str | None, severity_score: float | None,
                  latitude: float | None, longitude: float | None, address: str | None, mode: str,
                  source: str) -> dict:
    """detections: [{"category": code, "category_name": name, "confidence": float}]"""
    counts = Counter(d["category_name"] for d in detections)
    categories = [{"name": n, "count": c} for n, c in counts.most_common()]
    if mode != DetectionMode.MODEL:
        action = ("Manual inspection required",
                  "AI detection was not available for this report; a reviewer must assess the media.")
    elif not detections:
        action = ("Manual review", "The model found no damage above threshold; verify before closing.")
    else:
        action = ACTIONS.get(Severity(severity) if severity else Severity.LOW, ACTIONS[Severity.LOW])

    if detections:
        cat_text = ", ".join(f"{c['count']} × {c['name'].lower()}" for c in categories)
        headline = f"{len(detections)} damage(s) detected: {cat_text}."
    elif mode == DetectionMode.MODEL:
        headline = "No road damage detected by the model."
    else:
        headline = "AI detection unavailable — awaiting manual review."

    loc = None
    if latitude is not None and longitude is not None:
        loc = {"latitude": round(latitude, 6), "longitude": round(longitude, 6), "address": address}

    text = headline
    if severity:
        text += f" Estimated inspection priority: {severity.upper()} (score {severity_score})."
    if loc:
        text += f" Location: {loc['latitude']}, {loc['longitude']}."
    text += f" Suggested action: {action[0]} — {action[1]}"

    return {
        "generator": "rule_based",
        "headline": headline,
        "damage_count": len(detections),
        "categories": categories,
        "severity": severity,
        "severity_score": severity_score,
        "location": loc,
        "source": source,
        "detection_mode": mode,
        "suggested_action": {"title": action[0], "detail": action[1]},
        "text": text,
        "narrative": None,
    }


def add_llm_narrative(summary: dict) -> dict:
    if not (settings.llm_base_url and settings.llm_model):
        return summary
    prompt = (
        "Write a 2-sentence road inspection note for a municipal engineer using ONLY these facts. "
        "Do not add measurements or facts that are not listed.\n" + summary["text"]
    )
    try:
        headers = {"Authorization": f"Bearer {settings.llm_api_key}"} if settings.llm_api_key else {}
        r = httpx.post(f"{settings.llm_base_url.rstrip('/')}/chat/completions", headers=headers,
                       timeout=settings.llm_timeout_s,
                       json={"model": settings.llm_model, "temperature": 0.2,
                             "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        narrative = r.json()["choices"][0]["message"]["content"].strip()
        return {**summary, "narrative": narrative[:1000], "generator": "rule_based+llm"}
    except Exception as exc:  # noqa: BLE001 - LLM is strictly optional
        log.warning("LLM narrative failed, using rule-based summary", extra={"error": str(exc)})
        return summary
