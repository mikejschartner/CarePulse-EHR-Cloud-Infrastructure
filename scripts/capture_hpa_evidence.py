"""Capture real kubectl HPA evidence frames + short stress for the demo video."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "demo" / "hpa_frames"
OUT.mkdir(parents=True, exist_ok=True)
NS = "carepulse"


def font(size: int):
    for name in (r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\cour.ttf"):
        if Path(name).exists():
            return ImageFont.truetype(name, size)
    return ImageFont.load_default()


def kubectl(*args: str) -> str:
    p = subprocess.run(["kubectl", "-n", NS, *args], capture_output=True, text=True, check=False)
    return (p.stdout or "") + (p.stderr or "")


def frame(title: str, body: str, name: str) -> Path:
    img = Image.new("RGB", (1280, 720), "#0D1117")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 1280, 64), fill="#16495E")
    d.text((24, 18), title, fill="white", font=font(26))
    y = 90
    for line in body.splitlines()[:28]:
        d.text((28, y), line[:110], fill="#C9D1D9", font=font(18))
        y += 22
    path = OUT / name
    img.save(path)
    return path


def main():
    # ensure at least 1 replica
    subprocess.run(["kubectl", "-n", NS, "scale", "deployment/api", "--replicas=1"], check=False)
    time.sleep(5)
    paths = []
    paths.append(
        frame(
            "Kubernetes HPA — before load (kind/carepulse)",
            kubectl("get", "hpa,deploy,pods"),
            "hpa_01_before.png",
        )
    )

    # start in-cluster load briefly
    loader = {
        "apiVersion": "v1",
        "kind": "Pod",
        "metadata": {"name": "demo-load", "namespace": NS},
        "spec": {
            "restartPolicy": "Never",
            "containers": [
                {
                    "name": "load",
                    "image": "python:3.12-slim",
                    "command": [
                        "python",
                        "-c",
                        "import json,time,urllib.request,threading\n"
                        "B='http://api:8000'\n"
                        "tok=json.loads(urllib.request.urlopen(urllib.request.Request(B+'/api/auth/login',data=json.dumps({'email':'elena.carter@example.test','password':'CarePulseDemo2026!'}).encode(),headers={'Content-Type':'application/json'})).read())['access_token']\n"
                        "H={'Authorization':'Bearer '+tok}\n"
                        "stop=time.time()+70\n"
                        "def w():\n"
                        "  while time.time()<stop:\n"
                        "    try:\n"
                        "      urllib.request.urlopen(urllib.request.Request(B+'/api/load/cpu?ms=80',headers=H),timeout=15).read()\n"
                        "    except Exception:\n"
                        "      pass\n"
                        "ts=[threading.Thread(target=w,daemon=True) for _ in range(20)]\n"
                        "[t.start() for t in ts]\n"
                        "[t.join() for t in ts]\n",
                    ],
                }
            ],
        },
    }
    mf = OUT / "demo-load.json"
    mf.write_text(json.dumps(loader), encoding="utf-8")
    subprocess.run(["kubectl", "delete", "pod", "-n", NS, "demo-load", "--ignore-not-found=true"], check=False)
    subprocess.run(["kubectl", "apply", "-f", str(mf)], check=True)

    for i in range(8):
        time.sleep(8)
        paths.append(
            frame(
                f"HPA under CPU stress — sample {i+1}",
                kubectl("get", "hpa,deploy,pods"),
                f"hpa_02_load_{i+1:02d}.png",
            )
        )

    subprocess.run(["kubectl", "delete", "pod", "-n", NS, "demo-load", "--ignore-not-found=true"], check=False)
    time.sleep(25)
    paths.append(
        frame(
            "HPA after traffic reduced — scale-down",
            kubectl("get", "hpa,deploy,pods"),
            "hpa_03_after.png",
        )
    )

    # comparison still from measured JSON
    cmp_path = ROOT / "docs" / "benchmarks" / "hpa_on_vs_off.json"
    if cmp_path.exists():
        data = json.loads(cmp_path.read_text(encoding="utf-8"))
        c = data.get("comparison", {})
        body = (
            "Identical in-cluster CPU-stress workload\n\n"
            f"HPA OFF  throughput={c.get('throughput_rps_off')} rps  p95={c.get('p95_ms_off')} ms  replicas={c.get('peak_replicas_off')}\n"
            f"HPA ON   throughput={c.get('throughput_rps_on')} rps  p95={c.get('p95_ms_on')} ms  replicas={c.get('peak_replicas_on')}\n\n"
            f"Throughput delta: {c.get('throughput_delta_pct')}%\n"
            "Bottleneck: intentional /api/load/cpu burn + host CPU caps.\n"
            "No fabricated latency."
        )
        paths.append(frame("Measured HPA on vs off", body, "hpa_04_compare.png"))

    print(json.dumps([str(p.name) for p in paths], indent=2))


if __name__ == "__main__":
    main()
