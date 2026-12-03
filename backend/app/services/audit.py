from fastapi import Request
from sqlalchemy.orm import Session

from app.core.rate_limit import client_ip
from app.core.security import hash_ip
from app.models import AuditLog, User


def audit(db: Session, action: str, entity_type: str, entity_id: object | None = None, *,
          actor: User | None = None, details: dict | None = None, request: Request | None = None) -> None:
    db.add(AuditLog(
        actor_id=actor.id if actor else None,
        action=action,
        entity_type=entity_type,
        entity_id=None if entity_id is None else str(entity_id),
        details=details or {},
        ip_hash=hash_ip(client_ip(request)) if request else None,
        request_id=getattr(request.state, "request_id", None) if request else None,
    ))
