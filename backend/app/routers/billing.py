from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models import InsuranceInfo, Invoice, User
from app.schemas import BillingOut

router = APIRouter(prefix="/api/billing", tags=["billing"])


@router.get("", response_model=BillingOut)
def get_billing(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role == "admin":
        raise HTTPException(status_code=403, detail="Access denied")
    patient_id = user.patient_id if user.role == "patient" else "10045872"
    if user.role == "patient" and not patient_id:
        raise HTTPException(status_code=403, detail="Access denied")
    ins = db.scalar(select(InsuranceInfo).where(InsuranceInfo.patient_id == patient_id))
    invoices = db.scalars(select(Invoice).where(Invoice.patient_id == patient_id)).all()
    insurance = {
        "plan_name": ins.plan_name if ins else "None",
        "member_id": ins.member_id if ins else "",
        "group_id": ins.group_id if ins else "",
        "policy_holder": ins.policy_holder if ins else "",
        "effective_date": ins.effective_date if ins else "",
        "renewal_date": ins.renewal_date if ins else "",
        "status": ins.status if ins else "Unknown",
    }
    return BillingOut(
        balance=ins.balance if ins else "$0.00",
        insurance=insurance,
        invoices=[
            {"id": i.id, "date": i.date, "description": i.description, "amount": i.amount, "status": i.status}
            for i in invoices
        ],
    )
