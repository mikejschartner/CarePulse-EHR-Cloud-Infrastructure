"""Allowlisted Docker Compose operations for local scaling. Never exposed to the frontend."""
from __future__ import annotations

import logging
import os
import subprocess
from typing import Any

from app.config import get_settings

logger = logging.getLogger("carepulse.docker")
settings = get_settings()


def _run(cmd: list[str], timeout: int = 60) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return proc.returncode, proc.stdout, proc.stderr
    except FileNotFoundError:
        return 127, "", "docker not found"
    except subprocess.TimeoutExpired:
        return 124, "", "command timed out"


def _compose_base() -> list[str]:
    cmd = ["docker", "compose", "-p", settings.compose_project]
    if settings.compose_file:
        cmd.extend(["-f", settings.compose_file])
    return cmd


def scale_api(replicas: int) -> dict[str, Any]:
    replicas = max(settings.min_replicas, min(settings.max_replicas, replicas))
    if not settings.docker_enabled:
        return {"ok": False, "replicas": replicas, "error": "docker disabled"}
    code, out, err = _run(
        _compose_base()
        + [
            "up",
            "-d",
            "--no-deps",
            "--scale",
            f"{settings.api_service_name}={replicas}",
            settings.api_service_name,
        ]
    )
    return {"ok": code == 0, "replicas": replicas, "stdout": out, "stderr": err}


def get_api_replica_count() -> int:
    code, out, err = _run(_compose_base() + ["ps", "-q", settings.api_service_name])
    if code != 0 or not out.strip():
        return 1
    return max(1, len([line for line in out.strip().splitlines() if line.strip()]))


def container_stats() -> dict[str, float]:
    """Return average CPU% and memory% across API containers using docker stats."""
    code, out, _ = _run(_compose_base() + ["ps", "-q", settings.api_service_name])
    ids = [line.strip() for line in out.splitlines() if line.strip()] if code == 0 else []
    if not ids:
        return {"cpu_percent": 0.0, "memory_percent": 0.0, "replicas": 1}

    code, stats_out, _ = _run(
        ["docker", "stats", "--no-stream", "--format", "{{.CPUPerc}}|{{.MemPerc}}", *ids],
        timeout=20,
    )
    cpus: list[float] = []
    mems: list[float] = []
    if code == 0:
        for line in stats_out.splitlines():
            try:
                cpu_s, mem_s = line.strip().split("|")
                cpus.append(float(cpu_s.replace("%", "").strip()))
                mems.append(float(mem_s.replace("%", "").strip()))
            except Exception:
                continue
    # Docker Desktop reports CPU% of the whole host. Normalize to a one-core scale so
    # lab targets like 35–65% are meaningful on multi-core machines (1 busy core ≈ 100%).
    raw = sum(cpus) / len(cpus) if cpus else 0.0
    host_cpus = max(1, os.cpu_count() or 1)
    normalized = min(100.0, raw * host_cpus)
    return {
        "cpu_percent": normalized,
        "cpu_percent_raw": raw,
        "memory_percent": sum(mems) / len(mems) if mems else 0.0,
        "replicas": len(ids),
        "host_cpus": float(host_cpus),
    }


def service_health() -> list[dict[str, Any]]:
    """Actual health from docker compose ps + inspect health status."""
    services = [
        ("EHR frontend / Nginx", "nginx", "box"),
        ("Backend API", settings.api_service_name, "server"),
        ("PostgreSQL", "db", "database"),
        ("Prometheus", "prometheus", "activity"),
    ]
    results = []
    for label, name, icon in services:
        code, out, _ = _run(_compose_base() + ["ps", "-a", "--format", "json", name])
        status = "Offline"
        detail = f"{name} · compose"
        replicas = 0
        if code == 0 and out.strip():
            # compose may emit one JSON object per line
            healthy = 0
            running = 0
            total = 0
            for line in out.splitlines():
                line = line.strip()
                if not line:
                    continue
                total += 1
                low = line.lower()
                if '"running"' in low or "running" in low:
                    running += 1
                if "healthy" in low:
                    healthy += 1
                if "unhealthy" in low:
                    status = "Degraded"
            replicas = running or total
            if status != "Degraded":
                if healthy > 0 or running > 0:
                    status = "Healthy"
                elif total > 0:
                    status = "Offline"
            detail = f"{replicas} container(s) · compose"
        if name == settings.api_service_name:
            detail = f"{get_api_replica_count()} API replicas · compose"
        results.append({"name": label, "detail": detail, "icon": icon, "status": status, "service": name})

    # Traffic generator is the in-process controller load loop (not a separate always-on locust)
    from app.services import lab_runtime

    results.append(
        {
            "name": "Traffic generator",
            "detail": "controller HTTP load",
            "icon": "activity",
            "status": "Healthy" if lab_runtime.STATE.running else "Idle",
            "service": "controller-load",
        }
    )
    return results


def restart_service(name: str) -> dict[str, Any]:
    allow = {settings.api_service_name, "db", "nginx", "locust", "prometheus"}
    if name not in allow:
        return {"ok": False, "error": "service not allowlisted"}
    code, out, err = _run(_compose_base() + ["restart", name], timeout=90)
    return {"ok": code == 0, "stdout": out, "stderr": err}
