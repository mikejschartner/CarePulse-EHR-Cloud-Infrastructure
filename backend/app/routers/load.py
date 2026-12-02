"""Bounded CPU/memory stress endpoints for real autoscaling demos (admin/lab only via nginx routing)."""
import math
import time

from fastapi import APIRouter, Depends, Query

from app.config import get_settings
from app.deps import require_roles
from app.models import User

router = APIRouter(prefix="/api/load", tags=["load"])
settings = get_settings()


@router.get("/cpu")
def cpu_burn(
    ms: int = Query(default=50, ge=5, le=250),
    user: User = Depends(require_roles("doctor", "admin")),
):
    """Busy-loop for up to 250ms per request to create measurable CPU for HPA/autoscaler demos."""
    deadline = time.perf_counter() + (ms / 1000.0)
    x = 0.0
    while time.perf_counter() < deadline:
        x += math.sqrt(12345.6789 + x) % 1.0
    return {"ok": True, "burn_ms": ms, "actor": user.role, "nonce": x}
