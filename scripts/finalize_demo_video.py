"""Rebuild demo MP4 from existing UI clip + HPA frames with finalized benchmark captions."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "demo"
HPA = OUT / "hpa_frames"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
WORK = Path(r"C:\Users\mikej\AppData\Local\Temp") / f"carepulse_final_{int(time.time())}"
WORK.mkdir(parents=True, exist_ok=True)

# Prefer last known good UI recording
UI_CANDIDATES = list(Path(r"C:\Users\mikej\AppData\Local\Temp").glob("carepulse_demo_*/assemble/ui.mp4"))
UI = max(UI_CANDIDATES, key=lambda p: p.stat().st_mtime) if UI_CANDIDATES else None


def run(cmd):
    subprocess.run(cmd, check=True)


def font(n):
    for f in (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"):
        if Path(f).exists():
            return ImageFont.truetype(f, n)
    return ImageFont.load_default()


def card(title, lines, path):
    img = Image.new("RGB", (1280, 720), "#F6F8FA")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 1280, 90), fill="#16495E")
    d.text((36, 28), "CarePulse EHR — verified demonstration", fill="white", font=font(28))
    d.text((36, 140), title, fill="#16495E", font=font(34))
    y = 220
    for line in lines:
        d.text((36, y), line, fill="#111C28", font=font(24))
        y += 40
    d.text((36, 660), "Fictional data · Controlled lab benchmark · Not HIPAA · Not production", fill="#536679", font=font(16))
    img.save(path)


def still(png, sec, out):
    run(
        [
            FFMPEG, "-y", "-loop", "1", "-i", str(png), "-t", str(sec),
            "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
            "-r", "30", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28", str(out),
        ]
    )


def main():
    clips = []
    chapters = [
        ("Local cloud portfolio lab", ["Compose + Nginx + FastAPI + Postgres", "Prometheus · controller lab · CarePulse.exe"], 7),
        ("Clinical workflows", ["Physician / patient messaging", "JWT + Argon2 · RBAC · durable DB writes"], 6),
        ("Admin diagnostics & traffic", ["Live container health and metrics", "CPU-stress workload · history panel"], 7),
        ("Kubernetes HPA (kind)", ["Controlled CPU-intensive benchmark", "Target 40% of request · min 1 · max 4"], 8),
        ("Automatic scale-out", ["Traffic rises → HPA provisions replicas", "Observed path: 1 → 2 → 3 → 4 ready pods"], 7),
        ("Measured results (HPA on vs off)", [
            "+260.9% throughput (20.2 → 73.1 rps)",
            "−56.7% p95 latency (1401 → 607 ms)",
            "Identical in-cluster CPU-stress workload",
        ], 16),
        ("Scale-down & recovery", ["Load stops → HPA returns to 1 replica", "Service stop → compose rollback restores health"], 12),
        ("CI/CD deploy", ["Pytest + image build · self-hosted deploy", "Manual workflow_dispatch when push events stall"], 10),
        ("Honest lab limits", ["Controlled CPU-intensive benchmark only", "Fictional data · $0 local stack · not production"], 8),
    ]
    for i, (t, lines, dur) in enumerate(chapters):
        png, mp4 = WORK / f"c{i}.png", WORK / f"c{i}.mp4"
        card(t, lines, png)
        still(png, dur, mp4)
        clips.append(mp4)
        if i == 1 and UI and UI.exists():
            clips.append(UI)
        if i == 3:
            for j, hp in enumerate(sorted(HPA.glob("hpa_*.png"))):
                out = WORK / f"h{j}.mp4"
                still(hp, 9 if any(k in hp.name for k in ("before", "after", "compare")) else 6, out)
                clips.append(out)

    concat = WORK / "list.txt"
    concat.write_text("\n".join(f"file '{c.resolve().as_posix()}'" for c in clips), encoding="utf-8")
    final = OUT / "carepulse-demo.mp4"
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p",
         "-movflags", "+faststart", "-an", str(final)])
    thumb = OUT / "carepulse-demo-thumb.jpg"
    run([FFMPEG, "-y", "-ss", "40", "-i", str(final), "-frames:v", "1", "-q:v", "3", "-update", "1", str(thumb)])
    (OUT / "demo_meta.json").write_text(json.dumps({
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "bytes": final.stat().st_size,
        "highlights": ["+260.9% throughput", "-56.7% p95", "HPA 1→4→1", "controlled CPU-intensive benchmark"],
        "ui_source": str(UI) if UI else None,
    }, indent=2), encoding="utf-8")
    print("FINAL", final, final.stat().st_size)


if __name__ == "__main__":
    main()
