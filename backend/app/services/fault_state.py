"""Shared fault-injection state readable by all API replicas via a mounted volume file."""
import json
import os
import time
from pathlib import Path

from app.config import get_settings

ALLOWED = {"None", "API delay", "Database slowdown", "Database unavailable", "Application error"}


def _path() -> Path:
    return Path(get_settings().fault_state_path)


def get_fault() -> str:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
        fault = data.get("fault", "None")
        return fault if fault in ALLOWED else "None"
    except Exception:
        return "None"


def set_fault(fault: str) -> str:
    if fault not in ALLOWED:
        raise ValueError("Invalid fault")
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"fault": fault, "updated": time.time()}), encoding="utf-8")
    return fault


def apply_fault_effects() -> None:
    """Called at the start of request handling to introduce controlled delays/errors."""
    fault = get_fault()
    if fault == "API delay":
        time.sleep(0.28)
    elif fault == "Database slowdown":
        time.sleep(0.18)
    elif fault == "Database unavailable":
        from fastapi import HTTPException

        raise HTTPException(status_code=503, detail="Database unavailable (injected fault)")
    elif fault == "Application error":
        from fastapi import HTTPException

        raise HTTPException(status_code=500, detail="Application error (injected fault)")
