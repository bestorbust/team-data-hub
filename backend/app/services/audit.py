from sqlalchemy import select

from app.models import AuditLog


def record_audit(db, actor, action, entity_type, entity_id=None, organisation_id=None, details=None):
    db.add(AuditLog(
        actor_user_id=getattr(actor, "id", None),
        organisation_id=organisation_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details or {},
    ))


def list_audit(db, limit=100, before_id=None):
    query = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
    if before_id is not None:
        query = query.where(AuditLog.id < before_id)
    return db.scalars(query).all()
