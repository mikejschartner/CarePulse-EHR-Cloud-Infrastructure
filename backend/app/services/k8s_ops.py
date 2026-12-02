"""Allowlisted kubectl operations for kind/Minikube HPA demos. Never exposed to the browser."""
from __future__ import annotations

import json
import subprocess
from typing import Any

from app.config import get_settings

settings = get_settings()


def _run(cmd: list[str], timeout: int = 60) -> tuple[int, str, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return p.returncode, p.stdout, p.stderr
    except FileNotFoundError:
        return 127, "", "kubectl not found"
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def available() -> bool:
    code, out, _ = _run(["kubectl", "get", "ns", settings.k8s_namespace], timeout=15)
    return code == 0 and settings.k8s_namespace in out


def scale_api(replicas: int) -> dict[str, Any]:
    replicas = max(settings.min_replicas, min(settings.max_replicas, replicas))
    code, out, err = _run(
        [
            "kubectl",
            "-n",
            settings.k8s_namespace,
            "scale",
            f"deployment/{settings.k8s_api_deployment}",
            f"--replicas={replicas}",
        ]
    )
    return {"ok": code == 0, "replicas": replicas, "stdout": out, "stderr": err}


def get_api_replica_count() -> int:
    code, out, _ = _run(
        [
            "kubectl",
            "-n",
            settings.k8s_namespace,
            "get",
            f"deployment/{settings.k8s_api_deployment}",
            "-o",
            "jsonpath={.status.readyReplicas}",
        ]
    )
    if code != 0 or not out.strip():
        return 0
    try:
        return max(0, int(out.strip()))
    except ValueError:
        return 0


def get_desired_replicas() -> int:
    code, out, _ = _run(
        [
            "kubectl",
            "-n",
            settings.k8s_namespace,
            "get",
            f"deployment/{settings.k8s_api_deployment}",
            "-o",
            "jsonpath={.status.replicas}",
        ]
    )
    try:
        return int(out.strip() or "0")
    except ValueError:
        return 0


def container_stats() -> dict[str, float]:
    """Average pod CPU/memory from metrics-server (kubectl top)."""
    code, out, _ = _run(
        ["kubectl", "-n", settings.k8s_namespace, "top", "pods", "-l", f"app={settings.k8s_api_deployment}", "--no-headers"]
    )
    cpus: list[float] = []
    mems: list[float] = []
    if code == 0:
        for line in out.splitlines():
            parts = line.split()
            if len(parts) < 3:
                continue
            cpu_s, mem_s = parts[1], parts[2]
            # CPU like 25m or 1
            if cpu_s.endswith("m"):
                cpus.append(float(cpu_s[:-1]) / 10.0)  # millicores → rough % of 1000m request
            else:
                cpus.append(float(cpu_s) * 100.0)
            if mem_s.endswith("Mi"):
                mems.append(min(100.0, float(mem_s[:-2]) / 2.56))  # vs ~256Mi request
            elif mem_s.endswith("Gi"):
                mems.append(min(100.0, float(mem_s[:-2]) * 100))
    ready = get_api_replica_count() or 1
    return {
        "cpu_percent": sum(cpus) / len(cpus) if cpus else 0.0,
        "memory_percent": sum(mems) / len(mems) if mems else 0.0,
        "replicas": ready,
    }


def hpa_status() -> dict[str, Any]:
    code, out, err = _run(
        ["kubectl", "-n", settings.k8s_namespace, "get", "hpa", settings.k8s_hpa_name, "-o", "json"]
    )
    if code != 0:
        return {"ok": False, "error": err or out}
    data = json.loads(out)
    status = data.get("status", {})
    return {
        "ok": True,
        "currentReplicas": status.get("currentReplicas"),
        "desiredReplicas": status.get("desiredReplicas"),
        "currentMetrics": status.get("currentMetrics"),
        "conditions": status.get("conditions"),
    }


def service_health() -> list[dict[str, Any]]:
    items = [
        ("API deployment", settings.k8s_api_deployment, "server"),
        ("PostgreSQL", "db", "database"),
        ("Web / Nginx", "web", "box"),
    ]
    results = []
    for label, name, icon in items:
        code, out, _ = _run(
            ["kubectl", "-n", settings.k8s_namespace, "get", "deploy", name, "-o", "jsonpath={.status.readyReplicas}/{.status.replicas}"]
        )
        if code != 0 or not out.strip():
            # try statefulset/pod for db
            code2, out2, _ = _run(
                ["kubectl", "-n", settings.k8s_namespace, "get", "pods", "-l", f"app={name}", "--no-headers"]
            )
            status = "Healthy" if code2 == 0 and out2.strip() and "Running" in out2 else "Offline"
            detail = f"{name} · k8s"
        else:
            ready, _, total = out.partition("/")
            status = "Healthy" if ready == total and ready not in {"", "0"} else "Degraded"
            detail = f"{out} ready · k8s"
        results.append({"name": label, "detail": detail, "icon": icon, "status": status, "service": name})
    results.append({"name": "Traffic generator", "detail": "controller load · k8s/lab", "icon": "activity", "status": "Idle"})
    results.append({"name": "Prometheus", "detail": "optional scrape", "icon": "activity", "status": "Healthy"})
    return results


def restart_api() -> dict[str, Any]:
    code, out, err = _run(
        ["kubectl", "-n", settings.k8s_namespace, "rollout", "restart", f"deployment/{settings.k8s_api_deployment}"],
        timeout=120,
    )
    return {"ok": code == 0, "stdout": out, "stderr": err}
