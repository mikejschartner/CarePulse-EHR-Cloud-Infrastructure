from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
import io
import json

from app.config import get_settings
from app.database import get_db
from app.deps import require_roles
from app.models import LabSettings, PerformanceTest, SystemLog, User
from app.schemas import (
    FaultRequest,
    LabSettingsOut,
    LabSettingsUpdate,
    ScaleRequest,
    TestStartRequest,
    TrafficUpdate,
)
from app.services import lab_runtime
from app.services.fault_state import get_fault

router = APIRouter(prefix="/api", tags=["lab"])
settings = get_settings()


def _lab_out(lab: LabSettings) -> LabSettingsOut:
    return LabSettingsOut(
        auto=lab.auto,
        min=lab.min_replicas,
        max=lab.max_replicas,
        target=lab.target_cpu,
        cooldown=lab.cooldown,
        rate=lab.rate,
        duration=lab.duration,
        workload=lab.workload,
    )


def _get_lab(db: Session) -> LabSettings:
    lab = db.query(LabSettings).first()
    if not lab:
        lab = LabSettings()
        db.add(lab)
        db.commit()
        db.refresh(lab)
    return lab


def _report(row: PerformanceTest) -> dict:
    return {
        "id": row.id,
        "started": row.started.isoformat() if row.started else None,
        "ended": row.ended.isoformat() if row.ended else None,
        "status": row.status,
        "rate": row.rate,
        "duration": row.duration,
        "workload": row.workload,
        "fault": row.fault,
        "policy": row.policy or {},
        "elapsed": row.elapsed,
        "total": row.total,
        "errors": row.errors,
        "avgLatency": row.avg_latency,
        "p95Latency": row.p95_latency,
        "p99Latency": row.p99_latency,
        "peakLatency": row.peak_latency,
        "peakCpu": row.peak_cpu,
        "peakMemory": row.peak_memory,
        "peakReplicas": row.peak_replicas,
        "samples": row.samples or [],
        "scaleEvents": row.scale_events or [],
        "faultEvents": row.fault_events or [],
        "logs": row.logs or [],
        "recoveryResults": row.recovery_results or [],
    }


@router.get("/lab/settings", response_model=LabSettingsOut)
def get_lab_settings(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    return _lab_out(_get_lab(db))


@router.put("/lab/settings", response_model=LabSettingsOut)
def put_lab_settings(
    body: LabSettingsUpdate, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)
):
    if lab_runtime.STATE.running:
        raise HTTPException(status_code=409, detail="Stop the current test to edit policy")
    lab = _get_lab(db)
    if body.auto is not None:
        lab.auto = body.auto
    if body.min is not None:
        lab.min_replicas = min(body.min, settings.max_replicas)
    if body.max is not None:
        lab.max_replicas = min(max(body.max, lab.min_replicas), settings.max_replicas)
    if body.target is not None:
        lab.target_cpu = body.target
    if body.cooldown is not None:
        lab.cooldown = body.cooldown
    if body.rate is not None:
        lab.rate = min(body.rate, settings.max_rps)
    if body.duration is not None:
        lab.duration = min(body.duration, settings.max_duration_seconds)
    if body.workload is not None:
        lab.workload = body.workload
    if lab.max_replicas < lab.min_replicas:
        lab.max_replicas = lab.min_replicas
    db.commit()
    db.refresh(lab)
    return _lab_out(lab)


@router.post("/lab/settings/restore", response_model=LabSettingsOut)
def restore_lab(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    if lab_runtime.STATE.running:
        raise HTTPException(status_code=409, detail="Stop the current test first")
    lab = _get_lab(db)
    lab.auto = True
    lab.min_replicas = 1
    lab.max_replicas = 4
    lab.target_cpu = 65
    lab.cooldown = 5
    lab.rate = 25
    lab.duration = 30
    lab.workload = "Mixed clinical activity"
    db.commit()
    db.refresh(lab)
    return _lab_out(lab)


@router.post("/tests")
async def start_test(body: TestStartRequest, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    try:
        row = await lab_runtime.start_test(body.rate, body.duration, body.workload, body.fault, db)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _report(row)


@router.post("/tests/{test_id}/stop")
async def stop_test(test_id: str, user: User = Depends(require_roles("admin"))):
    if lab_runtime.STATE.test_id != test_id and lab_runtime.STATE.running:
        # allow stop of current regardless
        pass
    await lab_runtime.stop_test("Stopped")
    return {"ok": True}


@router.patch("/tests/{test_id}/traffic")
def patch_traffic(test_id: str, body: TrafficUpdate, user: User = Depends(require_roles("admin"))):
    if not lab_runtime.STATE.running:
        raise HTTPException(status_code=409, detail="No running test")
    lab_runtime.update_rate(body.rate)
    return {"ok": True, "rate": lab_runtime.STATE.rate}


@router.get("/tests")
def list_tests(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    rows = db.scalars(select(PerformanceTest).order_by(PerformanceTest.started.desc())).all()
    return [_report(r) for r in rows]


@router.get("/tests/{test_id}")
def get_test(test_id: str, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    row = db.get(PerformanceTest, test_id)
    if not row:
        raise HTTPException(status_code=404, detail="Test not found")
    return _report(row)


@router.get("/tests/{test_id}/export")
def export_test(test_id: str, user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    row = db.get(PerformanceTest, test_id)
    if not row:
        raise HTTPException(status_code=404, detail="Test not found")
    payload = json.dumps(_report(row), indent=2)
    return StreamingResponse(
        io.BytesIO(payload.encode("utf-8")),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="carepulse-test-{test_id}.json"'},
    )


@router.post("/scaling")
def scale(body: ScaleRequest, user: User = Depends(require_roles("admin"))):
    try:
        result = lab_runtime.manual_scale(delta=body.delta, replicas=body.replicas)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return result


@router.post("/faults")
def faults(body: FaultRequest, user: User = Depends(require_roles("admin"))):
    try:
        lab_runtime.record_fault_change(body.fault)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "fault": get_fault()}


@router.post("/recovery")
async def recovery(user: User = Depends(require_roles("admin"))):
    results = await lab_runtime.recover_services()
    return {"ok": True, "results": results}


@router.get("/metrics")
def metrics(user: User = Depends(require_roles("admin"))):
    return lab_runtime.snapshot_metrics()


@router.get("/logs")
def logs(user: User = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    live = lab_runtime.STATE.logs[:80]
    if live:
        return live
    rows = db.scalars(select(SystemLog).order_by(SystemLog.time.desc()).limit(80)).all()
    return [{"time": r.time.strftime("%H:%M:%S"), "level": r.level, "text": r.text} for r in rows]


@router.get("/health")
def health():
    # Public health — also used by load generator; apply mild fault effects only for delay types
    fault = get_fault()
    if fault == "API delay":
        import time

        time.sleep(0.05)
    return {"status": "ok", "service": "carepulse-api", "fault": fault}
