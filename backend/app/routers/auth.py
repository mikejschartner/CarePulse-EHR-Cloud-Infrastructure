from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import audit, check_login_lockout, client_ip, get_current_user
from app.models import LoginAttempt, User
from app.schemas import LoginRequest, TokenResponse, UserOut
from app.security import create_access_token, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])
settings = get_settings()


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    email = body.email.lower().strip()
    ip = client_ip(request)
    remaining = check_login_lockout(db, email, ip)
    if remaining > 0:
        audit(db, "Sign-in attempt", "Denied", "Unknown account", f"lockout {remaining}s")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed attempts. Try again in {remaining} seconds.",
        )

    user = db.scalar(select(User).where(User.email == email))
    ok = bool(user and user.is_active and verify_password(body.password, user.password_hash))
    db.add(LoginAttempt(email=email, ip=ip, success=ok))
    db.commit()

    if not ok:
        audit(db, "Sign-in attempt", "Denied")
        # Generic message; check if now locked
        rem = check_login_lockout(db, email, ip)
        detail = (
            f"Too many failed attempts. Try again in {rem} seconds."
            if rem
            else "Incorrect email or password. Please try again."
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)

    token = create_access_token(user.email, {"role": user.role})
    audit(db, "Sign in", "Allowed", user.label)
    response.set_cookie(
        key="carepulse_token",
        value=token,
        httponly=True,
        samesite="lax",
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)


@router.post("/logout")
def logout(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    audit(db, "Sign out", "Allowed", user.label)
    response.delete_cookie("carepulse_token", path="/")
    return {"ok": True}


@router.get("/demo-accounts")
def demo_accounts():
    """Public metadata for the login screen (no secrets beyond known demo password label)."""
    return {
        "password_hint": "CarePulseDemo2026!",
        "accounts": [
            {"email": "elena.carter@example.test", "name": "Dr. Elena Carter", "label": "Physician", "role": "doctor"},
            {"email": "lucas.bennett@example.test", "name": "Lucas Bennett", "label": "Patient", "role": "patient"},
            {"email": "admin@example.test", "name": "Alex Morgan", "label": "System administrator", "role": "admin"},
        ],
    }
