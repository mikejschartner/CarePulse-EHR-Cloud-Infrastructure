from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import Appointment, User
from app.schemas import AppointmentCreate, AppointmentOut, AppointmentStatusUpdate

router = APIRouter(prefix="/api", tags=["appointments"])


def _out(a: Appointment) -> AppointmentOut:
    return AppointmentOut(
        id=a.id,
        patient=a.patient_id,
        time=a.time,
        date=a.date,
        reason=a.reason,
        status=a.status,
    )


def _format_time(t: str) -> str:
    # Accept HH:MM from form or already-formatted
    if "AM" in t.upper() or "PM" in t.upper():
        return t
    try:
        h, m = map(int, t.split(":"))
        suffix = "AM" if h < 12 else "PM"
        h12 = h % 12 or 12
        return f"{h12}:{m:02d} {suffix}"
    except Exception:
        return t


@router.get("/appointments", response_model=list[AppointmentOut])
def list_appointments(user: User = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    rows = db.scalars(select(Appointment).order_by(Appointment.date, Appointment.time)).all()
    return [_out(a) for a in rows]


@router.get("/me/appointments", response_model=list[AppointmentOut])
def my_appointments(user: User = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Appointment).where(Appointment.patient_id == user.patient_id).order_by(Appointment.date)
    ).all()
    return [_out(a) for a in rows]


@router.post("/appointments", response_model=AppointmentOut)
def create_appointment(body: AppointmentCreate, user: User = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    a = Appointment(
        id=f"A-{int(datetime.now().timestamp() * 1000)}",
        patient_id=body.patient,
        date=body.date,
        time=_format_time(body.time),
        reason=body.reason,
        status="Confirmed",
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    return _out(a)


@router.patch("/appointments/{appointment_id}", response_model=AppointmentOut)
def update_status(
    appointment_id: str,
    body: AppointmentStatusUpdate,
    user: User = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    a = db.get(Appointment, appointment_id)
    if not a:
        raise HTTPException(status_code=404, detail="Appointment not found")
    if body.status not in {"Confirmed", "Check-in Due", "Completed", "Cancelled"}:
        raise HTTPException(status_code=400, detail="Invalid status")
    a.status = body.status
    db.commit()
    db.refresh(a)
    return _out(a)
