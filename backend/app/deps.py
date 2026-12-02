from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import AuditEvent, LoginAttempt, User
from app.security import decode_token

bearer = HTTPBearer(auto_error=False)
settings = get_settings()


def audit(db: Session, action: str, result: str, actor: str = "Unknown account", detail: str | None = None) -> None:
    db.add(AuditEvent(action=action, result=result, actor=actor, detail=detail))
    db.commit()


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    token = None
    if creds:
        token = creds.credentials
    if not token:
        token = request.cookies.get("carepulse_token")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    payload = decode_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    user = db.scalar(select(User).where(User.email == payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return user


def require_roles(*roles: str):
    def _inner(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user

    return _inner


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "local"


def check_login_lockout(db: Session, email: str, ip: str) -> int:
    """Return remaining lockout seconds, or 0 if allowed."""
    since = datetime.now(timezone.utc) - timedelta(seconds=settings.login_lockout_seconds)
    recent = db.scalars(
        select(LoginAttempt)
        .where(LoginAttempt.email == email.lower(), LoginAttempt.created_at >= since, LoginAttempt.success.is_(False))
        .order_by(LoginAttempt.created_at.desc())
    ).all()
    if len(recent) < settings.login_max_attempts:
        return 0
    oldest_in_window = recent[settings.login_max_attempts - 1].created_at
    if oldest_in_window.tzinfo is None:
        oldest_in_window = oldest_in_window.replace(tzinfo=timezone.utc)
    unlock = oldest_in_window + timedelta(seconds=settings.login_lockout_seconds)
    remaining = int((unlock - datetime.now(timezone.utc)).total_seconds())
    return max(0, remaining)
