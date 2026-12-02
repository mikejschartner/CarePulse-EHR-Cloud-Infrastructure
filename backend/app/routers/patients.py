from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import audit, get_current_user, require_roles
from app.models import Patient, User
from app.schemas import PatientCreate, PatientOut

router = APIRouter(prefix="/api/patients", tags=["patients"])


def _out(p: Patient) -> PatientOut:
    return PatientOut(
        id=p.id,
        name=p.name,
        age=p.age,
        sex=p.sex,
        dob=p.dob,
        phone=p.phone,
        email=p.email,
        city=p.city,
        allergies=p.allergies,
        conditions=p.conditions,
        medications=p.medications,
        status=p.status,
        last=p.last_visit,
        photo=p.photo,
    )


@router.get("", response_model=list[PatientOut])
def list_patients(user: User = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Patient).order_by(Patient.name)).all()
    return [_out(p) for p in rows]


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(patient_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.get(Patient, patient_id)
    if not p:
        raise HTTPException(status_code=404, detail="Patient not found")
    if user.role == "patient" and user.patient_id != patient_id:
        raise HTTPException(status_code=403, detail="Access denied")
    if user.role == "admin":
        raise HTTPException(status_code=403, detail="Access denied")
    return _out(p)


@router.post("", response_model=PatientOut, status_code=status.HTTP_201_CREATED)
def create_patient(body: PatientCreate, user: User = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    import time

    pid = str(int(time.time() * 1000))[-8:].zfill(8)
    # ensure uniqueness-ish
    while db.get(Patient, pid):
        pid = str(int(time.time() * 1000) + 1)[-8:]
    p = Patient(
        id=pid,
        name=body.name,
        age=body.age,
        sex=body.sex,
        dob=body.dob,
        phone=body.phone,
        email=str(body.email),
        city=body.city,
        allergies=body.allergies,
        conditions=body.conditions,
        medications=body.medications,
        status="Active",
        last_visit="New patient",
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    audit(db, "Patient created", "Allowed", user.label)
    return _out(p)
