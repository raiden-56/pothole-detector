"""Typed access to the `system_config` table with defaults."""
import copy

from sqlalchemy.orm import Session

from app.core.constants import DEFAULT_DUPLICATE_CONFIG, DEFAULT_SEVERITY_CONFIG
from app.models import SystemConfig

DEFAULTS: dict[str, tuple[dict, str]] = {
    "severity": (DEFAULT_SEVERITY_CONFIG, "Severity engine weights and thresholds"),
    "duplicates": (DEFAULT_DUPLICATE_CONFIG, "Duplicate detection radius, window and score weights"),
    "anonymous_reports": ({"enabled": True}, "Allow reports without an account (rate limited)"),
}


def _merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def get_config(db: Session, key: str) -> dict:
    default = DEFAULTS.get(key, ({}, ""))[0]
    row = db.get(SystemConfig, key)
    return _merge(default, row.value if row else {})


def set_config(db: Session, key: str, value: dict, user_id: int | None) -> SystemConfig:
    row = db.get(SystemConfig, key)
    if row is None:
        row = SystemConfig(key=key, value=value, description=DEFAULTS.get(key, ({}, ""))[1])
        db.add(row)
    else:
        row.value = value
    row.updated_by_id = user_id
    return row


def ensure_defaults(db: Session) -> None:
    for key, (value, desc) in DEFAULTS.items():
        if db.get(SystemConfig, key) is None:
            db.add(SystemConfig(key=key, value=copy.deepcopy(value), description=desc))
