"""Compose lab autoscaler on vs off with CPU stress workload; saves via admin API history."""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8080"
OUT = Path(__file__).resolve().parents[1] / "docs" / "benchmarks" / "compose_auto_on_vs_off.json"


def api(method, path, token=None, body=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode() or "{}")


def login():
    return api("POST", "/api/auth/login", body={"email": "admin@example.test", "password": "CarePulseDemo2026!"})[
        "access_token"
    ]


def wait_test(token, test_id, timeout=180):
    deadline = time.time() + timeout
    while time.time() < deadline:
        row = api("GET", f"/api/tests/{test_id}", token)
        print(
            f"  status={row.get('status')} elapsed={row.get('elapsed')} "
            f"replicas={row.get('peakReplicas')} total={row.get('total')} avg={row.get('avgLatency')}"
        )
        if row.get("status") not in (None, "Running"):
            return row
        time.sleep(5)
    return api("GET", f"/api/tests/{test_id}", token)


def ensure_idle(token):
    # stop any running test
    try:
        tests = api("GET", "/api/tests", token)
        for t in tests[:3]:
            if t.get("status") == "Running":
                api("POST", f"/api/tests/{t['id']}/stop", token)
                time.sleep(2)
    except Exception as e:
        print("idle warn", e)
    time.sleep(2)


def run_case(token, auto: bool, label: str):
    ensure_idle(token)
    for attempt in range(5):
        try:
            api(
                "PUT",
                "/api/lab/settings",
                token,
                {
                    "auto": auto,
                    "min": 1,
                    "max": 4,
                    "target": 35,
                    "cooldown": 5,
                    "rate": 25,
                    "duration": 55,
                    "workload": "CPU stress autoscaling",
                },
            )
            break
        except Exception as e:
            print("settings retry", e)
            ensure_idle(token)
            time.sleep(3)
    # pin to 1 before start via scaling endpoint
    try:
        api("POST", "/api/scaling", token, {"replicas": 1})
    except Exception as e:
        print("scale warn", e)
    time.sleep(3)
    row = api(
        "POST",
        "/api/tests",
        token,
        {"rate": 25, "duration": 55, "workload": "CPU stress autoscaling", "fault": "None"},
    )
    print(f"started {label}", row.get("id"))
    return wait_test(token, row["id"], timeout=200)


def main():
    token = login()
    print("Compose AUTO OFF...")
    off = run_case(token, False, "off")
    print("Compose AUTO ON...")
    on = run_case(token, True, "on")
    result = {
        "compose_auto_off": {
            "id": off.get("id"),
            "total": off.get("total"),
            "errors": off.get("errors"),
            "avgLatency": off.get("avgLatency"),
            "p95Latency": off.get("p95Latency"),
            "peakReplicas": off.get("peakReplicas"),
            "peakCpu": off.get("peakCpu"),
            "scaleEvents": off.get("scaleEvents"),
        },
        "compose_auto_on": {
            "id": on.get("id"),
            "total": on.get("total"),
            "errors": on.get("errors"),
            "avgLatency": on.get("avgLatency"),
            "p95Latency": on.get("p95Latency"),
            "peakReplicas": on.get("peakReplicas"),
            "peakCpu": on.get("peakCpu"),
            "scaleEvents": on.get("scaleEvents"),
        },
    }
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print("Wrote", OUT)


if __name__ == "__main__":
    main()
