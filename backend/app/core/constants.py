"""Domain constants: roles, permissions, statuses and allowed transitions."""
from enum import StrEnum


class RoleName(StrEnum):
    CITIZEN = "citizen"
    DEPT_ADMIN = "dept_admin"
    SUPER_ADMIN = "super_admin"


class Perm(StrEnum):
    REPORTS_CREATE = "reports:create"
    REPORTS_READ_OWN = "reports:read_own"
    REPORTS_READ_ALL = "reports:read_all"
    REPORTS_REVIEW = "reports:review"
    REPORTS_EXPORT = "reports:export"
    DETECTIONS_VERIFY = "detections:verify"
    MAINTENANCE_MANAGE = "maintenance:manage"
    TEAMS_MANAGE = "teams:manage"
    ANALYTICS_VIEW = "analytics:view"
    ANALYTICS_SYSTEM = "analytics:system"
    USERS_MANAGE = "users:manage"
    CITIES_MANAGE = "cities:manage"
    DEPARTMENTS_MANAGE = "departments:manage"
    ROLES_MANAGE = "roles:manage"
    CONFIG_MANAGE = "config:manage"
    MODELS_MANAGE = "models:manage"
    CATEGORIES_MANAGE = "categories:manage"
    AUDIT_VIEW = "audit:view"


PERMISSION_DESCRIPTIONS: dict[str, str] = {
    Perm.REPORTS_CREATE: "Submit damage reports",
    Perm.REPORTS_READ_OWN: "View own reports",
    Perm.REPORTS_READ_ALL: "View reports in own department/city (all for super admin)",
    Perm.REPORTS_REVIEW: "Change report status, review duplicates",
    Perm.REPORTS_EXPORT: "Export reports as CSV / GeoJSON",
    Perm.DETECTIONS_VERIFY: "Verify or correct AI detections",
    Perm.MAINTENANCE_MANAGE: "Create and manage maintenance tasks",
    Perm.TEAMS_MANAGE: "Manage inspection / repair teams",
    Perm.ANALYTICS_VIEW: "View department analytics",
    Perm.ANALYTICS_SYSTEM: "View system-wide analytics",
    Perm.USERS_MANAGE: "Manage users and admin accounts",
    Perm.CITIES_MANAGE: "Manage cities",
    Perm.DEPARTMENTS_MANAGE: "Manage departments",
    Perm.ROLES_MANAGE: "Manage role permissions",
    Perm.CONFIG_MANAGE: "Manage system configuration",
    Perm.MODELS_MANAGE: "Manage AI model versions and evaluations",
    Perm.CATEGORIES_MANAGE: "Manage damage categories",
    Perm.AUDIT_VIEW: "View audit logs",
}

DEFAULT_ROLE_PERMISSIONS: dict[str, list[str]] = {
    RoleName.CITIZEN: [Perm.REPORTS_CREATE, Perm.REPORTS_READ_OWN],
    RoleName.DEPT_ADMIN: [
        Perm.REPORTS_CREATE,
        Perm.REPORTS_READ_OWN,
        Perm.REPORTS_READ_ALL,
        Perm.REPORTS_REVIEW,
        Perm.REPORTS_EXPORT,
        Perm.DETECTIONS_VERIFY,
        Perm.MAINTENANCE_MANAGE,
        Perm.TEAMS_MANAGE,
        Perm.ANALYTICS_VIEW,
    ],
    RoleName.SUPER_ADMIN: [p.value for p in Perm],
}


class ReportStatus(StrEnum):
    SUBMITTED = "submitted"
    AI_PROCESSING = "ai_processing"
    UNDER_REVIEW = "under_review"
    VERIFIED = "verified"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    REPAIRED = "repaired"
    REJECTED = "rejected"


ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    ReportStatus.SUBMITTED: {ReportStatus.AI_PROCESSING, ReportStatus.UNDER_REVIEW, ReportStatus.REJECTED},
    ReportStatus.AI_PROCESSING: {ReportStatus.UNDER_REVIEW, ReportStatus.REJECTED},
    ReportStatus.UNDER_REVIEW: {ReportStatus.VERIFIED, ReportStatus.REJECTED, ReportStatus.AI_PROCESSING},
    ReportStatus.VERIFIED: {ReportStatus.ASSIGNED, ReportStatus.REJECTED, ReportStatus.UNDER_REVIEW},
    ReportStatus.ASSIGNED: {ReportStatus.IN_PROGRESS, ReportStatus.VERIFIED, ReportStatus.REJECTED},
    ReportStatus.IN_PROGRESS: {ReportStatus.REPAIRED, ReportStatus.ASSIGNED},
    ReportStatus.REPAIRED: {ReportStatus.IN_PROGRESS},
    ReportStatus.REJECTED: {ReportStatus.UNDER_REVIEW},
}

# Statuses an admin may set by hand. assigned / in_progress / repaired are driven by maintenance tasks.
MANUAL_STATUSES = {ReportStatus.UNDER_REVIEW, ReportStatus.VERIFIED, ReportStatus.REJECTED}

OPEN_STATUSES = {
    ReportStatus.SUBMITTED,
    ReportStatus.AI_PROCESSING,
    ReportStatus.UNDER_REVIEW,
    ReportStatus.VERIFIED,
    ReportStatus.ASSIGNED,
    ReportStatus.IN_PROGRESS,
}


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


SEVERITY_ORDER = {Severity.LOW: 1, Severity.MEDIUM: 2, Severity.HIGH: 3, Severity.CRITICAL: 4}


class TaskStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    VERIFIED = "verified"
    CANCELLED = "cancelled"


class MediaKind(StrEnum):
    IMAGE = "image"
    VIDEO = "video"
    ANNOTATED = "annotated"
    FRAME = "frame"
    BEFORE = "before"
    AFTER = "after"
    PROGRESS = "progress"


class DetectionSource(StrEnum):
    MODEL = "model"
    MANUAL = "manual"
    DEMO_SEED = "demo_seed"


class DetectionMode(StrEnum):
    """How the AI result for a report was produced. Shown to users verbatim."""

    MODEL = "model"  # real model inference
    DEMO = "demo"  # AI service has no trained model configured: no detections produced
    UNAVAILABLE = "unavailable"  # AI service unreachable / failed
    PENDING = "pending"


DEFAULT_CATEGORIES = [
    # code, name, weight, aliases (model class names that map to this category), description
    ("pothole", "Pothole", 1.0, ["pothole", "D40", "potholes"], "Bowl-shaped hole in the road surface"),
    ("alligator_crack", "Alligator crack", 0.8, ["alligator_crack", "D20", "alligator"],
     "Interconnected fatigue cracking resembling alligator skin"),
    ("longitudinal_crack", "Longitudinal crack", 0.55, ["longitudinal_crack", "D00", "longitudinal"],
     "Crack parallel to the road centreline"),
    ("transverse_crack", "Transverse crack", 0.55, ["transverse_crack", "D10", "transverse"],
     "Crack perpendicular to the road centreline"),
    ("surface_deterioration", "Surface deterioration", 0.45, ["surface_deterioration", "ravelling"],
     "Ravelling, stripping or general wearing of the surface"),
    ("damaged_patch", "Damaged patch", 0.6, ["damaged_patch", "patch"], "Failed or deteriorated repair patch"),
]

DEFAULT_SEVERITY_CONFIG: dict = {
    "min_confidence": 0.25,
    "large_area_ratio": 0.10,
    "count_bonus": 4.0,
    "count_bonus_cap": 15.0,
    "visual_weight": 0.2,
    "thresholds": {"critical": 75.0, "high": 55.0, "medium": 30.0},
    # Overrides per category code; falls back to damage_categories.severity_weight
    "category_weights": {},
}

DEFAULT_DUPLICATE_CONFIG: dict = {
    "radius_m": 30.0,
    "window_days": 120,
    "suggest_threshold": 0.6,
    "weights": {"distance": 0.45, "image": 0.35, "category": 0.20},
}
