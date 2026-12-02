"""In-process lab runtime: coordinates Locust HTTP load, metrics sampling, autoscaling and persistence."""
from __future__ import annotations

import asyncio
import logging
import statistics
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import SessionLocal
from app.models import LabSettings, PerformanceTest, SystemLog
from app.services import orchestrator
from app.services.fault_state import get_fault, set_fault

logger = logging.getLogger("carepulse.lab")
settings = get_settings()

WORKLOAD_PATHS = {
    "Mixed clinical activity": ["/api/health", "/api/auth/me", "/api/patients", "/api/appointments", "/api/records"],
    "Patient record lookups": ["/api/health", "/api/patients", "/api/records"],
    "Save medical records": ["/api/health", "/api/records"],
    "Appointment requests": ["/api/health", "/api/appointments"],
    # CPU-heavy path for real autoscaling demos (bounded burn in /api/load/cpu)
    "CPU stress autoscaling": ["/api/load/cpu?ms=80", "/api/load/cpu?ms=80", "/api/health"],
}


@dataclass
class RuntimeState:
    running: bool = False
    test_id: Optional[str] = None
    rate: int = 25
    duration: int = 30
    workload: str = "Mixed clinical activity"
    fault: str = "None"
    elapsed: int = 0
    total: int = 0
    errors: int = 0
    latencies: list[float] = field(default_factory=list)
    samples: list[dict[str, Any]] = field(default_factory=list)
    scale_events: list[dict[str, Any]] = field(default_factory=list)
    fault_events: list[dict[str, Any]] = field(default_factory=list)
    logs: list[dict[str, Any]] = field(default_factory=list)
    recovery_results: list[dict[str, Any]] = field(default_factory=list)
    replicas: int = 1
    peak_replicas: int = 1
    last_scale: float = 0
    policy: dict[str, Any] = field(default_factory=dict)
    task: Optional[asyncio.Task] = None
    started_at: Optional[str] = None
    token: Optional[str] = None
    avg_latency: float = 0
    p95: float = 0
    p99: float = 0
    cpu: float = 0
    memory: float = 0


STATE = RuntimeState()
_lock = asyncio.Lock()


def _now_label() -> str:
    return datetime.now().strftime("%H:%M:%S")


def log_event(level: str, text: str) -> None:
    entry = {"time": _now_label(), "level": level, "text": text}
    STATE.logs.insert(0, entry)
    STATE.logs = STATE.logs[:80]
    try:
        db = SessionLocal()
        db.add(SystemLog(level=level, text=text))
        db.commit()
        db.close()
    except Exception:
        pass


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((p / 100) * (len(ordered) - 1)))))
    return ordered[idx]


async def _login_admin_token(client: httpx.AsyncClient, base: str) -> Optional[str]:
    try:
        r = await client.post(
            f"{base}/api/auth/login",
            json={"email": "admin@example.test", "password": "CarePulseDemo2026!"},
            timeout=10,
        )
        if r.status_code == 200:
            return r.json().get("access_token")
    except Exception as exc:
        log_event("WARN", f"Load auth skipped: {exc}")
    return None


async def _fire_requests(client: httpx.AsyncClient, base: str, paths: list[str], count: int, headers: dict) -> tuple[int, int, list[float]]:
    ok = 0
    err = 0
    lats: list[float] = []

    async def one(path: str):
        nonlocal ok, err
        start = time.perf_counter()
        try:
            resp = await client.get(f"{base}{path}", headers=headers, timeout=5.0)
            elapsed_ms = (time.perf_counter() - start) * 1000
            lats.append(elapsed_ms)
            if resp.status_code >= 400:
                err += 1
            else:
                ok += 1
        except Exception:
            err += 1
            lats.append((time.perf_counter() - start) * 1000)

    # Cap burst size for host safety
    burst = min(count, settings.max_concurrent_users)
    tasks = []
    for i in range(burst):
        tasks.append(one(paths[i % len(paths)]))
    if tasks:
        await asyncio.gather(*tasks)
    # Account remaining as paced singles if rate > concurrent cap
    remaining = count - burst
    for i in range(max(0, remaining)):
        await one(paths[i % len(paths)])
    return ok, err, lats


def _load_policy(db: Session) -> dict[str, Any]:
    lab = db.query(LabSettings).first()
    if not lab:
        lab = LabSettings()
        db.add(lab)
        db.commit()
        db.refresh(lab)
    return {
        "auto": lab.auto,
        "min": lab.min_replicas,
        "max": lab.max_replicas,
        "target": lab.target_cpu,
        "cooldown": lab.cooldown,
        "rate": lab.rate,
        "duration": lab.duration,
        "workload": lab.workload,
    }


async def _autoscaler_tick() -> None:
    policy = STATE.policy
    stats = orchestrator.container_stats()
    cpu = stats["cpu_percent"]
    STATE.cpu = cpu
    STATE.memory = stats["memory_percent"]
    replicas = stats["replicas"]
    prev = STATE.replicas
    STATE.replicas = replicas
    STATE.peak_replicas = max(STATE.peak_replicas, replicas)

    # Kubernetes HPA: observe replica changes; do not fight the HPA with manual scale calls
    if settings.orchestrator == "k8s" and settings.k8s_use_hpa and policy.get("auto"):
        if replicas != prev:
            event = {
                "second": STATE.elapsed,
                "from": prev,
                "to": replicas,
                "reason": "Kubernetes HPA",
            }
            STATE.scale_events.append(event)
            STATE.last_scale = time.time()
            log_event("INFO", f"HPA replicas {prev} → {replicas} · CPU {cpu:.1f}%")
        return

    if not policy.get("auto"):
        return
    now = time.time()
    if now - STATE.last_scale < policy.get("cooldown", 5):
        return
    target = policy.get("target", 65)
    if cpu > target and replicas < policy.get("max", settings.max_replicas):
        new = replicas + 1
        result = orchestrator.scale_api(new)
        if result.get("ok"):
            event = {"second": STATE.elapsed, "from": replicas, "to": new, "reason": "CPU above target"}
            STATE.scale_events.append(event)
            STATE.replicas = new
            STATE.peak_replicas = max(STATE.peak_replicas, new)
            STATE.last_scale = now
            log_event("INFO", f"Autoscaled {replicas} → {new} · CPU {cpu:.1f}% above target")
    # Stronger hysteresis + longer effective cooldown on scale-down to avoid flapping
    elif (
        replicas > policy.get("min", 1)
        and cpu < target * 0.45
        and now - STATE.last_scale >= max(policy.get("cooldown", 5) * 2, 10)
    ):
        new = replicas - 1
        result = orchestrator.scale_api(new)
        if result.get("ok"):
            event = {"second": STATE.elapsed, "from": replicas, "to": new, "reason": "Demand reduced"}
            STATE.scale_events.append(event)
            STATE.replicas = new
            STATE.last_scale = now
            log_event("INFO", f"Autoscaled {replicas} → {new} · demand reduced")


def _persist_running(db: Session) -> None:
    if not STATE.test_id:
        return
    row = db.get(PerformanceTest, STATE.test_id)
    if not row:
        return
    row.elapsed = STATE.elapsed
    row.total = STATE.total
    row.errors = STATE.errors
    row.avg_latency = STATE.avg_latency
    row.p95_latency = STATE.p95
    row.p99_latency = STATE.p99
    row.peak_latency = max([s.get("latency", 0) for s in STATE.samples] or [0])
    row.peak_cpu = max([s.get("cpu", 0) for s in STATE.samples] or [0])
    row.peak_memory = max([s.get("memory", 0) for s in STATE.samples] or [0])
    row.peak_replicas = STATE.peak_replicas
    row.samples = STATE.samples
    row.scale_events = STATE.scale_events
    row.fault_events = STATE.fault_events
    row.logs = STATE.logs[:50]
    row.recovery_results = STATE.recovery_results
    db.commit()


async def _finish(status: str) -> None:
    STATE.running = False
    db = SessionLocal()
    try:
        if STATE.test_id:
            row = db.get(PerformanceTest, STATE.test_id)
            if row:
                row.status = status
                row.ended = datetime.now(timezone.utc)
                _persist_running(db)
        log_event("INFO", f"Test {status.lower()} · {STATE.total} requests")
    finally:
        db.close()


async def _run_loop() -> None:
    base = "http://nginx"  # internal compose network; fallback localhost
    paths = WORKLOAD_PATHS.get(STATE.workload, WORKLOAD_PATHS["Mixed clinical activity"])
    async with httpx.AsyncClient() as client:
        # Prefer nginx; fall back to local api
        for candidate in ("http://nginx", "http://api:8000", "http://127.0.0.1:8000"):
            try:
                r = await client.get(f"{candidate}/api/health", timeout=2)
                if r.status_code == 200:
                    base = candidate
                    break
            except Exception:
                continue

        token = await _login_admin_token(client, base)
        # Prefer doctor token for clinical endpoints
        try:
            r = await client.post(
                f"{base}/api/auth/login",
                json={"email": "elena.carter@example.test", "password": "CarePulseDemo2026!"},
                timeout=10,
            )
            if r.status_code == 200:
                token = r.json().get("access_token") or token
        except Exception:
            pass
        headers = {"Authorization": f"Bearer {token}"} if token else {}

        while STATE.running and STATE.elapsed < STATE.duration:
            second_start = time.perf_counter()
            rate = min(STATE.rate, settings.max_rps)
            ok, err, lats = await _fire_requests(client, base, paths, rate, headers)
            STATE.total += ok + err
            STATE.errors += err
            STATE.latencies.extend(lats[-500:])
            STATE.latencies = STATE.latencies[-2000:]
            STATE.avg_latency = statistics.fmean(lats) if lats else 0
            STATE.p95 = _percentile(STATE.latencies, 95)
            STATE.p99 = _percentile(STATE.latencies, 99)

            stats = orchestrator.container_stats()
            STATE.cpu = stats["cpu_percent"]
            STATE.memory = stats["memory_percent"]
            STATE.replicas = stats["replicas"]
            STATE.peak_replicas = max(STATE.peak_replicas, STATE.replicas)

            await _autoscaler_tick()

            STATE.elapsed += 1
            sample = {
                "second": STATE.elapsed,
                "rps": ok + err,
                "latency": STATE.avg_latency,
                "p95": STATE.p95,
                "p99": STATE.p99,
                "cpu": STATE.cpu,
                "memory": STATE.memory,
                "replicas": STATE.replicas,
                "errors": err,
                "fault": get_fault(),
            }
            STATE.samples.append(sample)
            if STATE.elapsed % 3 == 0 or err:
                level = "ERROR" if err else ("WARN" if get_fault() != "None" else "INFO")
                log_event(
                    level,
                    f"Measured: {ok + err} req, {err} errors, {STATE.avg_latency:.0f} ms avg, "
                    f"p95={STATE.p95:.0f}, replicas={STATE.replicas}",
                )

            db = SessionLocal()
            try:
                _persist_running(db)
            finally:
                db.close()

            # Pace to ~1 second ticks
            slept = time.perf_counter() - second_start
            if slept < 1:
                await asyncio.sleep(1 - slept)

        if STATE.running:
            await _finish("Completed")
        # if stopped externally, stop() already finishes


async def start_test(rate: int, duration: int, workload: str, fault: str, db: Session) -> PerformanceTest:
    async with _lock:
        if STATE.running:
            raise RuntimeError("A test is already running")
        rate = max(1, min(settings.max_rps, rate))
        duration = max(5, min(settings.max_duration_seconds, duration))
        policy = _load_policy(db)
        set_fault(fault if fault in {"None", "API delay", "Database slowdown", "Database unavailable", "Application error"} else "None")
        test_id = str(uuid.uuid4())
        # scale to min before start
        orchestrator.scale_api(policy["min"])
        row = PerformanceTest(
            id=test_id,
            status="Running",
            rate=rate,
            duration=duration,
            workload=workload,
            fault=fault,
            policy=policy,
            peak_replicas=policy["min"],
            samples=[],
            scale_events=[],
            fault_events=[],
            logs=[],
            recovery_results=[],
        )
        db.add(row)
        db.commit()
        db.refresh(row)

        STATE.running = True
        STATE.test_id = test_id
        STATE.rate = rate
        STATE.duration = duration
        STATE.workload = workload
        STATE.fault = fault
        STATE.elapsed = 0
        STATE.total = 0
        STATE.errors = 0
        STATE.latencies = []
        STATE.samples = []
        STATE.scale_events = []
        STATE.fault_events = [{"second": 0, "fault": fault}] if fault != "None" else []
        STATE.logs = []
        STATE.recovery_results = []
        STATE.replicas = policy["min"]
        STATE.peak_replicas = policy["min"]
        STATE.last_scale = 0
        STATE.policy = policy
        STATE.started_at = datetime.now(timezone.utc).isoformat()
        log_event("INFO", f"Test started: {rate} rps, {duration}s, {workload}")
        STATE.task = asyncio.create_task(_run_loop())
        return row


async def stop_test(reason: str = "Stopped") -> None:
    async with _lock:
        if not STATE.running:
            return
        STATE.running = False
        task = STATE.task
        if task:
            try:
                await asyncio.wait_for(asyncio.shield(task), timeout=3)
            except Exception:
                task.cancel()
        await _finish(reason)


def update_rate(rate: int) -> None:
    STATE.rate = max(1, min(settings.max_rps, rate))
    log_event("INFO", f"Traffic changed to {STATE.rate} rps")


def record_fault_change(fault: str) -> None:
    set_fault(fault)
    STATE.fault = fault
    if STATE.running:
        STATE.fault_events.append({"second": STATE.elapsed, "fault": fault})
    log_event("WARN" if fault != "None" else "INFO", f"Fault scenario: {fault}")


def manual_scale(delta: int | None = None, replicas: int | None = None) -> dict[str, Any]:
    if STATE.policy.get("auto") and STATE.running:
        raise RuntimeError("Switch to Manual mode before adjusting replicas during a test")
    current = orchestrator.get_api_replica_count()
    if replicas is None:
        replicas = current + (delta or 0)
    replicas = max(settings.min_replicas, min(settings.max_replicas, replicas))
    result = orchestrator.scale_api(replicas)
    if result.get("ok") and STATE.running:
        STATE.scale_events.append({"second": STATE.elapsed, "from": current, "to": replicas, "reason": "Manual adjustment"})
        STATE.replicas = replicas
        STATE.peak_replicas = max(STATE.peak_replicas, replicas)
        STATE.last_scale = time.time()
    log_event("INFO", f"Manual scale {current} → {replicas}")
    return result


def snapshot_metrics() -> dict[str, Any]:
    stats = orchestrator.container_stats()
    services = orchestrator.service_health()
    # Annotate API replicas
    for s in services:
        if s.get("service") == settings.api_service_name:
            s["detail"] = f"{stats['replicas']} API replicas · local"
            if get_fault() == "API delay":
                s["status"] = "Degraded"
        if s.get("service") == "db":
            if get_fault() == "Database unavailable":
                s["status"] = "Offline"
            elif get_fault() == "Database slowdown":
                s["status"] = "Degraded"
        if s.get("service") == "locust":
            s["status"] = "Healthy" if STATE.running else "Idle"
    return {
        "requests_total": STATE.total,
        "requests_per_second": float(STATE.samples[-1]["rps"]) if STATE.samples else 0.0,
        "errors_total": STATE.errors,
        "latency_ms_avg": STATE.avg_latency,
        "latency_ms_p95": STATE.p95,
        "latency_ms_p99": STATE.p99,
        "cpu_percent": stats["cpu_percent"] if not STATE.running else STATE.cpu or stats["cpu_percent"],
        "memory_percent": stats["memory_percent"] if not STATE.running else STATE.memory or stats["memory_percent"],
        "replicas": stats["replicas"],
        "services": services,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "test_running": STATE.running,
        "elapsed": STATE.elapsed,
        "duration": STATE.duration,
        "fault": get_fault(),
        "throughput": float(STATE.samples[-1]["rps"]) if STATE.samples else 0.0,
        "history": STATE.samples[-120:],
        "logs": STATE.logs[:40],
        "scale_events": STATE.scale_events,
        "test_id": STATE.test_id,
        "orchestrator": orchestrator.mode(),
        "hpa": orchestrator.hpa_status(),
    }


async def recover_services() -> list[dict[str, Any]]:
    results = []
    r = orchestrator.restart_api()
    entry = {"service": settings.api_service_name, "ok": r.get("ok"), "at": datetime.now(timezone.utc).isoformat()}
    results.append(entry)
    log_event("INFO" if r.get("ok") else "ERROR", f"Recovery restart API: {'ok' if r.get('ok') else 'failed'}")
    if STATE.running:
        STATE.recovery_results.extend(results)
    set_fault("None")
    STATE.fault = "None"
    return results
