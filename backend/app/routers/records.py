from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import audit, get_current_user, require_roles
from app.models import ClinicalRecord, User
from app.schemas import RecordCreate, RecordOut

router = APIRouter(prefix="/api", tags=["records"])


def _out(r: ClinicalRecord) -> RecordOut:
    return RecordOut(
        id=r.id,
        patient=r.patient_id,
        title=r.title,
        type=r.type,
        date=r.date,
        author=r.author,
        note=r.note,
    )


@router.get("/records", response_model=list[RecordOut])
def list_records(user: User = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    rows = db.scalars(select(ClinicalRecord).order_by(ClinicalRecord.created_at.desc())).all()
    return [_out(r) for r in rows]


@router.get("/me/records", response_model=list[RecordOut])
def my_records(user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(ClinicalRecord).where(ClinicalRecord.patient_id == user.patient_id).order_by(ClinicalRecord.created_at.desc())
    ).all()
    return [_out(r) for r in rows]


@router.post("/records", response_model=RecordOut)
def create_or_update_record(body: RecordCreate, user: User = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    date = datetime.now().strftime("%b %d, %Y")
    rid = body.id or f"R-{int(datetime.now().timestamp() * 1000)}"
    existing = db.get(ClinicalRecord, rid) if body.id else None
    if existing:
        existing.title = body.title
        existing.type = body.type
        existing.note = body.note
        existing.patient_id = body.patient
        db.commit()
        db.refresh(existing)
        audit(db, "Clinical record saved", "Allowed", user.label)
        return _out(existing)
    rec = ClinicalRecord(
        id=rid,
        patient_id=body.patient,
        title=body.title,
        type=body.type,
        date=date,
        author="Dr. E. Carter",
        note=body.note,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    audit(db, "Clinical record saved", "Allowed", user.label)
    return _out(rec)


@router.put("/records/{record_id}", response_model=RecordOut)
def update_record(record_id: str, body: RecordCreate, user: User = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    rec = db.get(ClinicalRecord, record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Record not found")
    rec.title = body.title
    rec.type = body.type
    rec.note = body.note
    rec.patient_id = body.patient
    db.commit()
    db.refresh(rec)
    audit(db, "Clinical record saved", "Allowed", user.label)
    return _out(rec)
