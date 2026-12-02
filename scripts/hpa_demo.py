"""Drive real Kubernetes HPA scale-up/down against kind CarePulse API and save measured results.

Usage (host with kubectl + kind carepulse cluster):
  python scripts/hpa_demo.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "benchmarks" / "hpa_autoscaling_results.json"
NS = "carepulse"
BASE = "http://127.0.0.1:18000"
PORT_FWD = None


def run(cmd: list[str], timeout: int = 60) -> tuple[int, str, str]:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    return p.returncode, p.stdout, p.stderr


def kubectl(*args: str, timeout: int = 60) -> str:
    code, out, err = run(["kubectl", "-n", NS, *args], timeout=timeout)
    if code != 0:
        raise RuntimeError(f"kubectl {' '.join(args)} failed: {err or out}")
    return out


def http_json(method: str, url: str, body: dict | None = None, headers: dict | None = None, timeout: float = 30):
    data = None
    hdrs = {"Content-Type": "application/json", **(headers or {})}
    if body is not None:
        data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def ensure_port_forward():
    global PORT_FWD
    # kill stale
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Get-NetTCPConnection -LocalPort 18000 -ErrorAction SilentlyContinue | "
                    "ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"],
                   capture_output=True)
    PORT_FWD = subprocess.Popen(
        ["kubectl", "-n", NS, "port-forward", "svc/api", "18000:8000"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(30):
        try:
            http_json("GET", f"{BASE}/api/health")
            return
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("port-forward to api failed")


def login() -> str:
    # Prefer doctor for /api/load/cpu
    for email in ("elena.carter@example.test", "admin@example.test"):
        try:
            data = http_json(
                "POST",
                f"{BASE}/api/auth/login",
                {"email": email, "password": "CarePulseDemo2026!"},
            )
            if data.get("access_token"):
                return data["access_token"]
        except Exception:
            continue
    raise RuntimeError("login failed — is seed data present in kind DB?")


def hpa_snapshot() -> dict:
    out = kubectl("get", "hpa", "api-hpa", "-o", "json")
    data = json.loads(out)
    status = data.get("status", {})
    metrics = status.get("currentMetrics") or []
    cpu = None
    for m in metrics:
        if m.get("type") == "Resource" and m.get("resource", {}).get("name") == "cpu":
            cpu = m["resource"].get("current", {}).get("averageUtilization")
    ready = kubectl("get", "deploy", "api", "-o", "jsonpath={.status.readyReplicas}").strip() or "0"
    return {
        "t": datetime.now(timezone.utc).isoformat(),
        "currentReplicas": status.get("currentReplicas"),
        "desiredReplicas": status.get("desiredReplicas"),
        "cpu_util_pct": cpu,
        "readyReplicas": int(ready),
    }


def fire_burst(token: str, rps: int, duration_s: int, ms: int = 80) -> dict:
    """Sustained CPU-stress HTTP load. Returns measured latency/throughput."""
    headers = {"Authorization": f"Bearer {token}"}
    stop_at = time.time() + duration_s
    latencies: list[float] = []
    ok = 0
    err = 0
    lock = threading.Lock()

    def worker():
        nonlocal ok, err
        while time.time() < stop_at:
            start = time.perf_counter()
            try:
                req = urllib.request.Request(
                    f"{BASE}/api/load/cpu?ms={ms}",
                    headers=headers,
                    method="GET",
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    resp.read()
                    code = resp.status
                elapsed = (time.perf_counter() - start) * 1000
                with lock:
                    latencies.append(elapsed)
                    if code >= 400:
                        err += 1
                    else:
                        ok += 1
            except Exception:
                elapsed = (time.perf_counter() - start) * 1000
                with lock:
                    err += 1
                    latencies.append(elapsed)
            # rough pacing: rps distributed across workers
            time.sleep(max(0.001, 1.0 / max(1, rps / 4)))

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(min(8, max(2, rps // 5)))]
    t0 = time.perf_counter()
    for th in threads:
        th.start()
    samples = []
    while time.time() < stop_at:
        snap = hpa_snapshot()
        with lock:
            recent = list(latencies[-50:])
            tot = ok + err
        avg = sum(recent) / len(recent) if recent else 0
        samples.append({**snap, "ok": ok, "err": err, "avg_latency_ms": round(avg, 1), "total": tot})
        print(
            f"  HPA desired={snap['desiredReplicas']} ready={snap['readyReplicas']} "
            f"cpu={snap['cpu_util_pct']}% avg_lat={avg:.0f}ms total={tot}",
            flush=True,
        )
        time.sleep(5)
    for th in threads:
        th.join(timeout=15)
    wall = time.perf_counter() - t0
    ordered = sorted(latencies)
    p95 = ordered[int(0.95 * (len(ordered) - 1))] if ordered else 0
    return {
        "duration_s": duration_s,
        "target_rps": rps,
        "requests": ok + err,
        "errors": err,
        "throughput_rps": round((ok + err) / wall, 2) if wall else 0,
        "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0,
        "p95_latency_ms": round(p95, 1),
        "samples": samples,
        "peak_replicas": max((s.get("readyReplicas") or 1) for s in samples) if samples else 1,
    }


def wait_replicas(min_ready: int, timeout: int = 180) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        snap = hpa_snapshot()
        print(f"  wait replicas: ready={snap['readyReplicas']} desired={snap['desiredReplicas']} cpu={snap['cpu_util_pct']}%")
        if snap["readyReplicas"] >= min_ready:
            return True
        time.sleep(5)
    return False


def main() -> int:
    print("=== CarePulse Kubernetes HPA demo ===")
    ensure_port_forward()
    token = login()
    print("Logged in; resetting to 1 replica (HPA min)...")
    # Ensure HPA owns scale: do not fight it long-term; briefly scale to 1 then let HPA act
    run(["kubectl", "-n", NS, "scale", "deployment/api", "--replicas=1"])
    time.sleep(8)

    # Phase A: rising load until scale-up
    print("Phase A: sustained CPU stress (expect HPA scale-up)...")
    phase_a = fire_burst(token, rps=40, duration_s=90, ms=100)
    scaled = wait_replicas(2, timeout=120)
    print(f"Scale-up observed: {scaled}; peak={phase_a['peak_replicas']}")

    # Phase B: hold load, measure with more replicas
    print("Phase B: continue load after scale (measure performance)...")
    phase_b = fire_burst(token, rps=40, duration_s=45, ms=100)

    # Phase C: idle for scale-down
    print("Phase C: stop traffic; wait for HPA scale-down...")
    scale_down_samples = []
    deadline = time.time() + 120
    while time.time() < deadline:
        snap = hpa_snapshot()
        scale_down_samples.append(snap)
        print(f"  scale-down watch: ready={snap['readyReplicas']} desired={snap['desiredReplicas']} cpu={snap['cpu_util_pct']}%")
        if snap["readyReplicas"] <= 1 and (snap["desiredReplicas"] or 1) <= 1:
            break
        time.sleep(10)

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "cluster": "kind/carepulse",
        "hpa_target_cpu": 40,
        "min_replicas": 1,
        "max_replicas": 4,
        "notes": (
            "Real Kubernetes HPA against kind. CPU stress via /api/load/cpu. "
            "No fabricated latency. Improvements depend on host capacity."
        ),
        "phase_a_scale_up_load": phase_a,
        "phase_b_post_scale_load": phase_b,
        "phase_c_scale_down": scale_down_samples,
        "scale_up_verified": scaled,
        "comparison": {
            "before_or_during_scale_avg_ms": phase_a["avg_latency_ms"],
            "after_scale_avg_ms": phase_b["avg_latency_ms"],
            "before_peak_replicas": phase_a["peak_replicas"],
            "after_peak_replicas": phase_b["peak_replicas"],
            "latency_delta_ms": round(phase_b["avg_latency_ms"] - phase_a["avg_latency_ms"], 1),
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")
    print(json.dumps(result["comparison"], indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    finally:
        if PORT_FWD:
            PORT_FWD.terminate()
