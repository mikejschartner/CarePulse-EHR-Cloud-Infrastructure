"""Controlled failure + recovery + restart persistence checks. Saves summary JSON."""
from __future__ import annotations

import json
import subprocess
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "http://127.0.0.1:8080"
OUT = Path(__file__).resolve().parents[1] / "docs" / "benchmarks" / "reliability_results.json"


def api(method, path, token=None, body=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=45) as resp:
        return json.loads(resp.read().decode() or "{}")


def main():
    tok = api("POST", "/api/auth/login", body={"email": "admin@example.test", "password": "CarePulseDemo2026!"})[
        "access_token"
    ]
    doctor = api(
        "POST", "/api/auth/login", body={"email": "elena.carter@example.test", "password": "CarePulseDemo2026!"}
    )["access_token"]

    patients = api("GET", "/api/patients", doctor)
    pid = patients[0]["id"]
    marker = f"reliability-{int(time.time())}"
    rec = api(
        "POST",
        "/api/records",
        doctor,
        {"patient": pid, "type": "Other", "title": marker, "note": "Persist across restart"},
    )

    # Inject application error fault
    api("POST", "/api/faults", tok, {"fault": "Application error"})
    time.sleep(1)
    metrics = api("GET", "/api/metrics", tok)
    fault_seen = metrics.get("fault")

    # Recovery
    recovery = api("POST", "/api/recovery", tok)
    time.sleep(3)
    metrics2 = api("GET", "/api/metrics", tok)

    # Restart API container (compose) then verify record
    subprocess.run(
        ["docker", "compose", "-p", "carepulse", "restart", "api"],
        cwd=str(Path(__file__).resolve().parents[1]),
        check=False,
        capture_output=True,
    )
    # wait healthy
    for _ in range(40):
        try:
            urllib.request.urlopen(BASE + "/api/health", timeout=3)
            break
        except Exception:
            time.sleep(1)
    time.sleep(2)
    doctor2 = api(
        "POST", "/api/auth/login", body={"email": "elena.carter@example.test", "password": "CarePulseDemo2026!"}
    )["access_token"]
    records = api("GET", "/api/records", doctor2)
    found = any(r.get("title") == marker for r in records)

    # unauthorized after recovery
    unauth = None
    try:
        urllib.request.urlopen(BASE + "/api/patients", timeout=5)
        unauth = "unexpected_ok"
    except Exception as e:
        unauth = str(getattr(e, "code", e))

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "fault_injected": fault_seen,
        "recovery": recovery,
        "fault_after_recovery": metrics2.get("fault"),
        "record_marker": marker,
        "record_persisted_after_api_restart": found,
        "unauthorized_without_token": unauth,
        "services_after": metrics2.get("services"),
    }
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print("Wrote", OUT)
    assert found, "record missing after restart"
    assert fault_seen == "Application error"
    print("RELIABILITY_OK")


if __name__ == "__main__":
    main()
