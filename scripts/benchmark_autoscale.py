"""Run identical workloads with autoscaling ON vs OFF; print measured comparison."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8080"
RATE = 40
DURATION = 45
WORKLOAD = "Mixed clinical activity"


def req(method: str, path: str, data=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None if data is None else json.dumps(data).encode()
    r = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
    with urllib.request.urlopen(r, timeout=60) as resp:
        raw = resp.read().decode()
        return resp.status, json.loads(raw) if raw else None


def login_admin() -> str:
    _, body = req("POST", "/api/auth/login", {"email": "admin@example.test", "password": "CarePulseDemo2026!"})
    return body["access_token"]


def wait_idle(token: str, timeout: int = 120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        _, m = req("GET", "/api/metrics", token=token)
        if not m.get("test_running"):
            return
        time.sleep(2)
    raise TimeoutError("test still running")


def run_case(token: str, auto: bool, label: str) -> dict:
    print(f"\n=== {label}: auto={auto} rate={RATE} duration={DURATION}s ===")
    req(
        "PUT",
        "/api/lab/settings",
        {
            "auto": auto,
            "min": 1,
            "max": 4 if auto else 1,
            "target": 40,
            "cooldown": 5,
            "rate": RATE,
            "duration": DURATION,
            "workload": WORKLOAD,
        },
        token=token,
    )
    if not auto:
        req("POST", "/api/scaling", {"replicas": 1}, token=token)
        time.sleep(3)
    else:
        req("POST", "/api/scaling", {"replicas": 1}, token=token)
        time.sleep(3)

    wait_idle(token)
    _, test = req(
        "POST",
        "/api/tests",
        {"rate": RATE, "duration": DURATION, "workload": WORKLOAD, "fault": "None"},
        token=token,
    )
    tid = test["id"]
    print("started", tid)
    # wait for completion
    deadline = time.time() + DURATION + 40
    while time.time() < deadline:
        _, m = req("GET", "/api/metrics", token=token)
        if not m.get("test_running"):
            break
        print(
            f"  t={m.get('elapsed')} total={m.get('requests_total')} "
            f"avg={m.get('latency_ms_avg'):.1f} p95={m.get('latency_ms_p95'):.1f} "
            f"replicas={m.get('replicas')} cpu={m.get('cpu_percent'):.1f}"
        )
        time.sleep(5)
    wait_idle(token, 60)
    _, report = req("GET", f"/api/tests/{tid}", token=token)
    summary = {
        "label": label,
        "auto": auto,
        "id": tid,
        "status": report["status"],
        "total": report["total"],
        "errors": report["errors"],
        "avgLatency": round(report["avgLatency"], 2),
        "p95Latency": round(report["p95Latency"], 2),
        "p99Latency": round(report["p99Latency"], 2),
        "peakCpu": round(report["peakCpu"], 2),
        "peakMemory": round(report["peakMemory"], 2),
        "peakReplicas": report["peakReplicas"],
        "scaleEvents": report.get("scaleEvents") or [],
        "elapsed": report["elapsed"],
    }
    print("RESULT", json.dumps(summary, indent=2))
    return summary


def main():
    token = login_admin()
    off = run_case(token, False, "autoscaling_OFF_fixed_1_replica")
    time.sleep(5)
    on = run_case(token, True, "autoscaling_ON_1_to_4")
    out = {
        "workload": WORKLOAD,
        "rate_rps": RATE,
        "duration_s": DURATION,
        "comparison": [off, on],
        "notes": [
            "Values measured from live controller HTTP generator through Nginx.",
            "No synthetic latency inflation.",
        ],
    }
    path = "docs/benchmarks/autoscale_comparison.json"
    import pathlib

    pathlib.Path("docs/benchmarks").mkdir(parents=True, exist_ok=True)
    pathlib.Path(path).write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("\nWrote", path)
    print("\nCOMPARE")
    print(f"{'metric':20} {'OFF':>12} {'ON':>12}")
    for k in ("total", "errors", "avgLatency", "p95Latency", "p99Latency", "peakCpu", "peakReplicas"):
        print(f"{k:20} {off[k]!s:>12} {on[k]!s:>12}")


if __name__ == "__main__":
    main()
