"""Rebuild final demo MP4 to 5–8 minutes using existing UI clip + longer HPA evidence holds."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "demo"
HPA_DIR = OUT_DIR / "hpa_frames"
STAGING = Path(r"C:\Users\mikej\AppData\Local\Temp\carepulse_demo_1796237386")
UI = STAGING / "assemble" / "ui.mp4"
WORK = Path(r"C:\Users\mikej\AppData\Local\Temp") / f"carepulse_extend_{int(time.time())}"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
WORK.mkdir(parents=True, exist_ok=True)


def run(cmd):
    subprocess.run(cmd, check=True)


def font(size):
    for n in (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"):
        if Path(n).exists():
            return ImageFont.truetype(n, size)
    return ImageFont.load_default()


def card(text: str, path: Path, sub: str = ""):
    img = Image.new("RGB", (1280, 720), "#F6F8FA")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 1280, 90), fill="#16495E")
    d.text((40, 28), "CarePulse EHR — Live demonstration", fill="white", font=font(28))
    d.text((40, 220), text, fill="#16495E", font=font(34))
    if sub:
        d.text((40, 300), sub, fill="#536679", font=font(22))
    d.text((40, 660), "Fictional data · Local lab · Not HIPAA · Not production", fill="#536679", font=font(16))
    img.save(path)


def still(png: Path, seconds: float, out: Path):
    run(
        [
            FFMPEG,
            "-y",
            "-loop",
            "1",
            "-i",
            str(png),
            "-t",
            str(seconds),
            "-vf",
            "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
            "-r",
            "30",
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "28",
            str(out),
        ]
    )


def main():
    if not UI.exists():
        raise SystemExit(f"missing UI clip {UI}")
    clips = []

    chapters = [
        ("CarePulse.exe launches Compose stack", "Nginx :8080 · API · Postgres · Prometheus · controller", 10),
        ("Physician & patient messaging", "JWT sessions · RBAC · PostgreSQL persistence", 8),
        ("Administrator lab controls", "Live diagnostics · CPU-stress traffic · history panel", 8),
        ("Kubernetes HPA on kind", "metrics-server · 40% CPU target · min 1 / max 4", 10),
        ("Autoscaling evidence", "Replicas rise under load · traffic spreads · scale-down", 8),
        ("Measured comparison", "HPA off 20.2 rps → on 73.1 rps (+261% throughput)", 12),
        ("Reliability & CI/CD", "Fault recovery · 401/403 · GitHub Actions self-hosted deploy", 10),
        ("Terraform local provisioning", "null_resource + local_file dotenv · docker compose up", 9),
    ]
    for i, (t, s, dur) in enumerate(chapters):
        png = WORK / f"ch_{i}.png"
        mp4 = WORK / f"ch_{i}.mp4"
        card(t, png, s)
        still(png, dur, mp4)
        clips.append(mp4)
        if i == 1:
            clips.append(UI)
        if i == 3:
            for j, png_h in enumerate(sorted(HPA_DIR.glob("hpa_*.png"))):
                out = WORK / f"hpa_{j}.mp4"
                dur_h = 11 if any(k in png_h.name for k in ("before", "after", "compare")) else 7
                still(png_h, dur_h, out)
                clips.append(out)

    concat = WORK / "concat.txt"
    concat.write_text("\n".join(f"file '{c.resolve().as_posix()}'" for c in clips), encoding="utf-8")
    final = OUT_DIR / "carepulse-demo.mp4"
    run(
        [
            FFMPEG,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "26",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-an",
            str(final),
        ]
    )
    thumb = OUT_DIR / "carepulse-demo-thumb.jpg"
    run([FFMPEG, "-y", "-ss", "25", "-i", str(final), "-frames:v", "1", "-q:v", "3", "-update", "1", str(thumb)])
    (OUT_DIR / "demo_meta.json").write_text(
        json.dumps(
            {
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "bytes": final.stat().st_size,
                "notes": "Extended assembly: live UI webm/mp4 + real HPA frames + chapter cards",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("FINAL", final, final.stat().st_size)


if __name__ == "__main__":
    main()
