from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import audit, get_current_user, require_roles
from app.models import Message, TeamMessage, TeamThread, User
from app.schemas import MessageCreate, MessageOut, ThreadOut

router = APIRouter(prefix="/api/messages", tags=["messages"])


@router.get("")
def list_messages(user: User = Depends(require_roles("doctor", "patient")), db: Session = Depends(get_db)):
    # Patient portal conversation is tied to the authenticated patient (or Lucas for doctor demo)
    patient_id = user.patient_id if user.role == "patient" else "10045872"
    msgs = db.scalars(
        select(Message).where(Message.patient_id == patient_id).order_by(Message.created_at)
    ).all()
    portal = [
        MessageOut(
            id=m.id,
            patient_id=m.patient_id,
            from_role=m.sender_role,
            text=m.text,
            time=m.created_at,
            read=m.read,
        )
        for m in msgs
    ]

    threads: list[ThreadOut] = []
    if user.role == "doctor":
        for t in db.scalars(select(TeamThread).order_by(TeamThread.id)).all():
            tmsgs = db.scalars(select(TeamMessage).where(TeamMessage.thread_id == t.id).order_by(TeamMessage.id)).all()
            threads.append(
                ThreadOut(
                    id=t.id,
                    name=t.name,
                    subject=t.subject,
                    time=t.updated_label,
                    messages=[{"text": m.text, "me": m.is_mine} for m in tmsgs],
                )
            )
    return {"portal": portal, "threads": threads}


@router.post("")
def send_message(body: MessageCreate, user: User = Depends(require_roles("doctor", "patient")), db: Session = Depends(get_db)):
    text = body.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty message")

    # Team thread reply (doctor only)
    if body.thread_id is not None and user.role == "doctor":
        thread = db.get(TeamThread, body.thread_id)
        if not thread:
            raise HTTPException(status_code=404, detail="Thread not found")
        db.add(TeamMessage(thread_id=thread.id, text=text, is_mine=True))
        thread.updated_label = "Just now"
        db.commit()
        audit(db, "Message sent", "Allowed", user.label)
        return {"ok": True, "kind": "team"}

    patient_id = user.patient_id if user.role == "patient" else "10045872"
    if user.role == "patient" and not user.patient_id:
        raise HTTPException(status_code=403, detail="No patient linkage")

    msg = Message(
        patient_id=patient_id,
        sender_role=user.role,
        sender_name=user.name,
        text=text,
        read=False,
    )
    db.add(msg)
    db.commit()
    audit(db, "Message sent", "Allowed", user.label)
    return {"ok": True, "kind": "portal", "id": msg.id}


@router.post("/mark-read")
def mark_read(user: User = Depends(require_roles("doctor", "patient")), db: Session = Depends(get_db)):
    patient_id = user.patient_id if user.role == "patient" else "10045872"
    other = "doctor" if user.role == "patient" else "patient"
    rows = db.scalars(
        select(Message).where(Message.patient_id == patient_id, Message.sender_role == other, Message.read.is_(False))
    ).all()
    for m in rows:
        m.read = True
    db.commit()
    return {"ok": True, "updated": len(rows)}
