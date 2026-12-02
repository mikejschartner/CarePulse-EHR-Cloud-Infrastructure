"""Compare identical CPU-stress workloads with HPA enabled vs pinned to 1 replica."""
from __future__ import annotations

import json
import subprocess
import threading
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "benchmarks" / "hpa_on_vs_off.json"
NS = "carepulse"
BASE = "http://127.0.0.1:18000"
PORT_FWD = None


def run(cmd, timeout=60):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    return p.returncode, p.stdout, p.stderr


def kubectl(*args, timeout=60):
    code, out, err = run(["kubectl", "-n", NS, *args], timeout=timeout)
    if code != 0:
        raise RuntimeError(err or out)
    return out


def http_json(method, url, body=None, headers=None, timeout=30):
    data = None
    hdrs = {"Content-Type": "application/json", **(headers or {})}
    if body is not None:
        data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def ensure_pf():
    global PORT_FWD
    subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "Get-NetTCPConnection -LocalPort 18000 -ErrorAction SilentlyContinue | "
            "ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }",
        ],
        capture_output=True,
    )
    PORT_FWD = subprocess.Popen(
        ["kubectl", "-n", NS, "port-forward", "svc/api", "18000:8000"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(40):
        try:
            http_json("GET", f"{BASE}/api/health")
            return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("port-forward failed")


def login():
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
            pass
    raise RuntimeError("login failed")


def set_hpa(enabled: bool):
    if enabled:
        # restore normal HPA 1-4 @ 40%
        run(
            [
                "kubectl",
                "-n",
                NS,
                "patch",
                "hpa",
                "api-hpa",
                "--type=merge",
                "-p",
                '{"spec":{"minReplicas":1,"maxReplicas":4}}',
            ]
        )
        run(["kubectl", "-n", NS, "scale", "deployment/api", "--replicas=1"])
    else:
        # pin: min=max=1 so HPA cannot scale
        run(
            [
                "kubectl",
                "-n",
                NS,
                "patch",
                "hpa",
                "api-hpa",
                "--type=merge",
                "-p",
                '{"spec":{"minReplicas":1,"maxReplicas":1}}',
            ]
        )
        run(["kubectl", "-n", NS, "scale", "deployment/api", "--replicas=1"])
    time.sleep(10)


def ready():
    out = kubectl("get", "deploy", "api", "-o", "jsonpath={.status.readyReplicas}").strip() or "0"
    return int(out)


def load_test(token: str, workers: int, duration_s: int, ms: int = 80) -> dict:
    """Open-loop concurrency: N workers each request continuously (measures capacity)."""
    headers = {"Authorization": f"Bearer {token}"}
    stop_at = time.time() + duration_s
    ok = err = 0
    lats: list[float] = []
    lock = threading.Lock()
    peak = ready()

    def worker():
        nonlocal ok, err, peak
        while time.time() < stop_at:
            t0 = time.perf_counter()
            try:
                req = urllib.request.Request(f"{BASE}/api/load/cpu?ms={ms}", headers=headers)
                with urllib.request.urlopen(req, timeout=15) as resp:
                    resp.read()
                    code = resp.status
                dt = (time.perf_counter() - t0) * 1000
                with lock:
                    lats.append(dt)
                    if code >= 400:
                        err += 1
                    else:
                        ok += 1
                    peak = max(peak, ready())
            except Exception:
                dt = (time.perf_counter() - t0) * 1000
                with lock:
                    err += 1
                    lats.append(dt)

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(workers)]
    wall0 = time.perf_counter()
    for th in threads:
        th.start()
    # sample replicas during run
    samples = []
    while time.time() < stop_at:
        samples.append({"t": time.time(), "ready": ready()})
        time.sleep(5)
    for th in threads:
        th.join(timeout=20)
    wall = time.perf_counter() - wall0
    ordered = sorted(lats)
    p95 = ordered[int(0.95 * (len(ordered) - 1))] if ordered else 0
    return {
        "workers": workers,
        "duration_s": duration_s,
        "requests": ok + err,
        "errors": err,
        "error_rate_pct": round(100 * err / max(1, ok + err), 2),
        "throughput_rps": round((ok + err) / wall, 2) if wall else 0,
        "avg_latency_ms": round(sum(lats) / len(lats), 1) if lats else 0,
        "p95_latency_ms": round(p95, 1),
        "peak_replicas": peak,
        "replica_samples": samples,
    }


def main():
    print("=== HPA on vs off capacity compare ===")
    ensure_pf()
    token = login()

    print("Run A: HPA disabled (pinned 1 replica)...")
    set_hpa(False)
    off = load_test(token, workers=16, duration_s=60, ms=80)
    print(json.dumps({k: off[k] for k in off if k != "replica_samples"}, indent=2))

    print("Run B: HPA enabled (1-4 @ 40% CPU)...")
    set_hpa(True)
    # warm: let traffic drive scale, then measure
    warm = load_test(token, workers=16, duration_s=75, ms=80)
    print("warm peak replicas", warm["peak_replicas"])
    on = load_test(token, workers=16, duration_s=60, ms=80)
    print(json.dumps({k: on[k] for k in on if k != "replica_samples"}, indent=2))

    # restore HPA
    set_hpa(True)

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "method": "Identical concurrent CPU-stress workers; HPA off pins maxReplicas=1; HPA on allows 1-4",
        "bottleneck_note": (
            "Each /api/load/cpu request intentionally burns CPU (~80ms). Per-request latency floor "
            "stays near burn time; HPA primarily increases aggregate throughput and reduces queueing "
            "under concurrency. Do not expect large avg-latency drops from scaling alone."
        ),
        "hpa_off": off,
        "hpa_on_warmup": warm,
        "hpa_on": on,
        "comparison": {
            "throughput_rps_off": off["throughput_rps"],
            "throughput_rps_on": on["throughput_rps"],
            "throughput_delta_pct": round(
                100 * (on["throughput_rps"] - off["throughput_rps"]) / max(0.01, off["throughput_rps"]), 1
            ),
            "p95_ms_off": off["p95_latency_ms"],
            "p95_ms_on": on["p95_latency_ms"],
            "peak_replicas_off": off["peak_replicas"],
            "peak_replicas_on": on["peak_replicas"],
            "errors_off": off["errors"],
            "errors_on": on["errors"],
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Wrote", OUT)
    print(json.dumps(result["comparison"], indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    finally:
        if PORT_FWD:
            PORT_FWD.terminate()
