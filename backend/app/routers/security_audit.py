from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_roles
from app.models import AuditEvent, User
from app.schemas import AuditOut

router = APIRouter(prefix="/api/security", tags=["security"])


@router.get("/audit", response_model=list[AuditOut])
def audit_log(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditEvent).order_by(AuditEvent.time.desc()).limit(200)).all()
    return [AuditOut(time=r.time, action=r.action, result=r.result, actor=r.actor) for r in rows]
