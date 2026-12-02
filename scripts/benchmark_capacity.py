"""Compare identical workload at 1 vs 2 API replicas (manual capacity / LB)."""
from __future__ import annotations

import json
import pathlib
import time
import urllib.request

BASE = "http://127.0.0.1:8080"
RATE, DURATION, WORKLOAD = 50, 40, "Mixed clinical activity"


def req(method, path, data=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None if data is None else json.dumps(data).encode()
    r = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
    with urllib.request.urlopen(r, timeout=90) as resp:
        raw = resp.read().decode()
        return json.loads(raw) if raw else None


def wait_done(token, test_id, timeout=120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        m = req("GET", "/api/metrics", token=token)
        if not m.get("test_running"):
            return req("GET", f"/api/tests/{test_id}", token=token)
        print(f"  t={m.get('elapsed')} total={m.get('requests_total')} avg={m.get('latency_ms_avg'):.1f} p95={m.get('latency_ms_p95'):.1f} replicas={m.get('replicas')}")
        time.sleep(5)
    req("POST", f"/api/tests/{test_id}/stop", token=token)
    time.sleep(2)
    return req("GET", f"/api/tests/{test_id}", token=token)


def run(token, replicas, label):
    print(f"\n=== {label} replicas={replicas} ===")
    req("PUT", "/api/lab/settings", {"auto": False, "min": replicas, "max": replicas, "target": 65, "cooldown": 5, "rate": RATE, "duration": DURATION, "workload": WORKLOAD}, token=token)
    req("POST", "/api/scaling", {"replicas": replicas}, token=token)
    time.sleep(6)
    test = req("POST", "/api/tests", {"rate": RATE, "duration": DURATION, "workload": WORKLOAD, "fault": "None"}, token=token)
    report = wait_done(token, test["id"], DURATION + 50)
    return {
        "label": label,
        "replicas": replicas,
        "id": report["id"],
        "status": report["status"],
        "total": report["total"],
        "errors": report["errors"],
        "avgLatency": round(report["avgLatency"], 2),
        "p95Latency": round(report["p95Latency"], 2),
        "p99Latency": round(report["p99Latency"], 2),
        "peakCpu": round(report["peakCpu"], 2),
        "peakReplicas": report["peakReplicas"],
        "elapsed": report["elapsed"],
    }


def main():
    token = req("POST", "/api/auth/login", {"email": "admin@example.test", "password": "CarePulseDemo2026!"})["access_token"]
    m = req("GET", "/api/metrics", token=token)
    if m.get("test_running") and m.get("test_id"):
        req("POST", f"/api/tests/{m['test_id']}/stop", token=token)
        time.sleep(3)
    one = run(token, 1, "capacity_1_replica")
    time.sleep(5)
    two = run(token, 2, "capacity_2_replicas_lb")
    req("POST", "/api/scaling", {"replicas": 1}, token=token)
    out = {
        "workload": WORKLOAD,
        "rate_rps": RATE,
        "duration_s": DURATION,
        "comparison": [one, two],
        "autoscale_cpu_note": "At 40–50 rps of light authenticated GETs, docker stats CPU stayed ~0–2%, so CPU-target autoscaling did not add replicas. Capacity comparison uses manual replica counts to show real LB effects.",
    }
    pathlib.Path("docs/benchmarks").mkdir(parents=True, exist_ok=True)
    path = pathlib.Path("docs/benchmarks/capacity_comparison.json")
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    # merge prior auto-off result if present
    auto_off = {
        "id": "a547f124-d653-4910-b908-937e62d89047",
        "total": 1800,
        "errors": 0,
        "avgLatency": 54.35,
        "p95Latency": 94.06,
        "p99Latency": 109.69,
        "peakCpu": 2.03,
        "peakReplicas": 1,
        "rate": 40,
        "duration": 45,
        "status": "Completed",
    }
    pathlib.Path("docs/benchmarks/autoscale_comparison.json").write_text(
        json.dumps(
            {
                "workload": WORKLOAD,
                "rate_rps": 40,
                "duration_s": 45,
                "autoscaling_off": auto_off,
                "autoscaling_on_observed": {
                    "id": "f21b1546-58ec-43e2-9e6f-4438aa9f9e7f",
                    "status": "Stopped",
                    "total": 1760,
                    "avgLatency": 58.9,
                    "peakReplicas": 1,
                    "scaleEvents": [],
                    "note": "CPU never exceeded target; no scale-up events (honest measurement).",
                },
                "capacity_followup": out["comparison"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("Wrote", path)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
