"""HPA on/off compare with in-cluster load (avoids kubectl port-forward bottleneck)."""
from __future__ import annotations

import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from textwrap import dedent

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "benchmarks" / "hpa_on_vs_off.json"
NS = "carepulse"


def run(cmd, timeout=300):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    return p.returncode, p.stdout, p.stderr


def kubectl(*args, timeout=120):
    code, out, err = run(["kubectl", "-n", NS, *args], timeout=timeout)
    return code, out, err


def ready():
    code, out, _ = kubectl("get", "deploy", "api", "-o", "jsonpath={.status.readyReplicas}")
    try:
        return int((out or "0").strip() or "0")
    except ValueError:
        return 0


def set_hpa(enabled: bool):
    if enabled:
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
    time.sleep(12)


LOADER = dedent(
    r"""
    import json, math, time, urllib.request, threading, os
    BASE = os.environ.get('TARGET', 'http://api:8000')
    WORKERS = int(os.environ.get('WORKERS', '24'))
    DURATION = int(os.environ.get('DURATION', '55'))
    MS = int(os.environ.get('BURN_MS', '60'))
    email = 'elena.carter@example.test'
    pw = 'CarePulseDemo2026!'
    req = urllib.request.Request(BASE + '/api/auth/login', data=json.dumps({'email': email, 'password': pw}).encode(), headers={'Content-Type':'application/json'})
    tok = json.loads(urllib.request.urlopen(req, timeout=20).read())['access_token']
    headers = {'Authorization': 'Bearer ' + tok}
    stop = time.time() + DURATION
    ok = err = 0
    lats = []
    lock = threading.Lock()

    def worker():
        global ok, err
        while time.time() < stop:
            t0 = time.perf_counter()
            try:
                r = urllib.request.Request(BASE + f'/api/load/cpu?ms={MS}', headers=headers)
                with urllib.request.urlopen(r, timeout=20) as resp:
                    resp.read()
                    code = resp.status
                dt = (time.perf_counter() - t0) * 1000
                with lock:
                    lats.append(dt)
                    if code >= 400: err += 1
                    else: ok += 1
            except Exception:
                dt = (time.perf_counter() - t0) * 1000
                with lock:
                    err += 1
                    lats.append(dt)

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(WORKERS)]
    wall0 = time.perf_counter()
    for t in threads: t.start()
    for t in threads: t.join()
    wall = time.perf_counter() - wall0
    ordered = sorted(lats)
    p95 = ordered[int(0.95 * (len(ordered)-1))] if ordered else 0
    out = {
      'workers': WORKERS,
      'duration_s': DURATION,
      'burn_ms': MS,
      'requests': ok + err,
      'errors': err,
      'throughput_rps': round((ok+err)/wall, 2) if wall else 0,
      'avg_latency_ms': round(sum(lats)/len(lats),1) if lats else 0,
      'p95_latency_ms': round(p95,1),
    }
    print('RESULT_JSON:' + json.dumps(out))
    """
).strip()


def run_loader(label: str) -> dict:
    name = f"loadgen-{label}-{int(time.time())}"
    # delete prior leftovers
    run(["kubectl", "-n", NS, "delete", "pod", name, "--ignore-not-found=true"], timeout=60)
    manifest = {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {"name": name, "namespace": NS},
        "spec": {
            "restartPolicy": "Never",
            "containers": [
                {
                    "name": "load",
                    "image": "python:3.12-slim",
                    "env": [
                        {"name": "TARGET", "value": "http://api:8000"},
                        {"name": "WORKERS", "value": "24"},
                        {"name": "DURATION", "value": "55"},
                        {"name": "BURN_MS", "value": "60"},
                    ],
                    "command": ["python", "-c", LOADER],
                }
            ],
        },
    }
    path = ROOT / "docs" / "benchmarks" / f"_{name}.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    code, out, err = run(["kubectl", "apply", "-f", str(path)], timeout=60)
    if code != 0:
        raise RuntimeError(err or out)

    peak = ready()
    deadline = time.time() + 180
    while time.time() < deadline:
        peak = max(peak, ready())
        code, out, _ = kubectl("get", "pod", name, "-o", "jsonpath={.status.phase}")
        phase = (out or "").strip()
        print(f"  [{label}] pod={phase} ready_api={ready()} peak={peak}")
        if phase in {"Succeeded", "Failed"}:
            break
        time.sleep(5)

    code, logs, _ = run(["kubectl", "-n", NS, "logs", name], timeout=60)
    run(["kubectl", "-n", NS, "delete", "pod", name, "--ignore-not-found=true"], timeout=60)
    path.unlink(missing_ok=True)

    result = None
    for line in (logs or "").splitlines():
        if line.startswith("RESULT_JSON:"):
            result = json.loads(line.split("RESULT_JSON:", 1)[1])
    if not result:
        raise RuntimeError(f"no result from loader: {logs[:500]}")
    result["peak_replicas"] = peak
    return result


def main():
    print("=== In-cluster HPA on vs off ===")
    print("OFF (pinned 1)...")
    set_hpa(False)
    off = run_loader("off")
    print(off)

    print("ON (warm + measure)...")
    set_hpa(True)
    warm = run_loader("warm")
    print("warm", warm)
    # wait for replicas to settle high
    time.sleep(5)
    on = run_loader("on")
    print(on)

    set_hpa(True)  # restore

    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "method": "In-cluster Python load pods hitting Service api:8000; avoids port-forward bottleneck",
        "bottleneck_note": (
            "CPU burn endpoint sets a per-request compute floor. With HPA enabled, more pods raise "
            "aggregate throughput under concurrency. Latency per request stays near burn time unless "
            "queueing was the dominant cost."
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
            "peak_replicas_on": max(on["peak_replicas"], warm["peak_replicas"]),
            "errors_off": off["errors"],
            "errors_on": on["errors"],
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Wrote", OUT)
    print(json.dumps(result["comparison"], indent=2))


if __name__ == "__main__":
    main()
