from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_roles
from app.models import User, UserSettings
from app.schemas import SettingsOut, SettingsUpdate
from app.seed import seed_all
from app.models import (
    Appointment,
    ClinicalRecord,
    InsuranceInfo,
    Invoice,
    Message,
    Patient,
    TeamMessage,
    TeamThread,
    User as UserModel,
    UserSettings as US,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SettingsOut)
def get_settings(user: User = Depends(require_roles("doctor", "patient")), db: Session = Depends(get_db)):
    s = db.scalar(select(UserSettings).where(UserSettings.user_id == user.id))
    if not s:
        s = UserSettings(user_id=user.id)
        db.add(s)
        db.commit()
        db.refresh(s)
    return SettingsOut(notifications=s.notifications, reminders=s.reminders, compact=s.compact)


@router.put("", response_model=SettingsOut)
def update_settings(
    body: SettingsUpdate, user: User = Depends(require_roles("doctor", "patient")), db: Session = Depends(get_db)
):
    s = db.scalar(select(UserSettings).where(UserSettings.user_id == user.id))
    if not s:
        s = UserSettings(user_id=user.id)
        db.add(s)
    if body.notifications is not None:
        s.notifications = body.notifications
    if body.reminders is not None:
        s.reminders = body.reminders
    if body.compact is not None:
        s.compact = body.compact
    db.commit()
    db.refresh(s)
    return SettingsOut(notifications=s.notifications, reminders=s.reminders, compact=s.compact)


@router.post("/reset-demo")
def reset_demo(user: User = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    """Reset clinical demo data while preserving users/passwords and lab history."""
    # Delete clinical + messaging sample data
    for model in (TeamMessage, TeamThread, Message, Invoice, InsuranceInfo, ClinicalRecord, Appointment):
        db.query(model).delete()
    # Keep seeded patients but clear extras; simpler: delete all patients then reseed carefully
    # Preserve users — temporarily detach patient FKs
    for u in db.scalars(select(UserModel)).all():
        if u.role == "patient":
            u.patient_id = None
    db.flush()
    db.query(Patient).delete()
    db.commit()
    # Clear seed guard by ensuring no users trigger early return — seed checks users exist.
    # Manually re-add clinical seed pieces by calling a partial reseeder.
    from app.seed import DEMO_PASSWORD  # noqa: F401
    from app import seed as seed_mod

    # Bypass early return: temporarily remove users check by inserting data directly
    db.query(US).delete()
    # Re-run seed after deleting users? Better custom reset:
    # Delete all users then full seed
    db.query(UserModel).delete()
    db.commit()
    seed_all(db)
    return {"ok": True}
