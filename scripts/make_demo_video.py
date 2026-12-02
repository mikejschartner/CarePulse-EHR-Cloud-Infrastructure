"""Build a captioned demo MP4 from live UI screenshots + benchmark stills (free stack)."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "demo"
FRAMES = OUT_DIR / "frames"
OUT_DIR.mkdir(parents=True, exist_ok=True)
FRAMES.mkdir(parents=True, exist_ok=True)

W, H = 1280, 720
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def font(size: int):
    for name in (
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ):
        p = Path(name)
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def slide(title: str, body: list[str], accent="#0B6E8F", seconds=4) -> Path:
    img = Image.new("RGB", (W, H), "#F6F8FA")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 90), fill="#16495E")
    d.text((40, 28), "CarePulse EHR — Cloud Portfolio Demo", fill="white", font=font(28))
    d.text((40, 120), title, fill=accent, font=font(36))
    y = 190
    for line in body:
        d.text((40, y), line, fill="#111C28", font=font(22))
        y += 36
    d.text((40, H - 50), "Fictional data · Local lab · Not HIPAA · Not production", fill="#536679", font=font(16))
    path = FRAMES / f"slide_{len(list(FRAMES.glob('slide_*.png'))):03d}.png"
    img.save(path)
    # duplicate duration via later ffmpeg concat with duration
    meta = path.with_suffix(".json")
    meta.write_text(json.dumps({"seconds": seconds}), encoding="utf-8")
    return path


def captioned_shot(src: Path, caption: str, seconds=5) -> Path:
    base = Image.open(src).convert("RGB")
    base = base.resize((W, H - 100), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (W, H), "#111C28")
    canvas.paste(base, (0, 0))
    d = ImageDraw.Draw(canvas)
    d.rectangle((0, H - 100, W, H), fill="#16495E")
    d.text((24, H - 70), caption, fill="white", font=font(22))
    path = FRAMES / f"shot_{len(list(FRAMES.glob('shot_*.png'))):03d}.png"
    canvas.save(path)
    path.with_suffix(".json").write_text(json.dumps({"seconds": seconds}), encoding="utf-8")
    return path


def main():
    # Clear old frames
    for p in FRAMES.glob("*"):
        p.unlink()

    slide(
        "CarePulse EHR",
        [
            "Cloud infrastructure, automation & reliability lab",
            "FastAPI · PostgreSQL · Docker · Nginx · Prometheus",
            "Kubernetes manifests · Terraform · GitHub Actions",
            "AI-assisted build · $0 local stack · fictional clinical data",
        ],
        seconds=5,
    )
    slide(
        "Architecture",
        [
            "Browser → Nginx (:8080) → API replicas + Controller",
            "PostgreSQL named volume preserves records & test history",
            "Docker socket only on controller (never in the browser)",
            "Prometheus scrapes real /api/prometheus metrics",
        ],
        seconds=5,
    )

    # Prefer existing UI screenshots from carepulse-ui/screenshots
    shots = ROOT / "carepulse-ui" / "screenshots"
    mapping = [
        ("login.png", "Sign-in: physician, patient, and admin roles (Argon2 + JWT)", 4),
        ("patient-portal.png", "Patient portal: own records & appointments only", 4),
        ("patient-messages.png", "Patient sends a care-team message", 4),
        ("doctor-patient-messages.png", "Physician inbox shows the patient message and can reply", 5),
        ("chart.png", "Clinical chart & persistent records in PostgreSQL", 4),
        ("operations.png", "Admin Cloud Operations: real HTTP load controls", 5),
        ("diagnostics-running.png", "Live diagnostics: latency, throughput, replicas, health", 5),
        ("test-history.png", "Historical tests saved for comparison & JSON export", 4),
        ("security-audit.png", "Security audit log (server-side, sanitized)", 4),
    ]
    for name, caption, sec in mapping:
        src = shots / name
        if src.exists():
            captioned_shot(src, caption, sec)

    # Benchmark slide with actual numbers
    slide(
        "Measured results (this host)",
        [
            "50 rps × 40s identical workload:",
            "1 replica → avg 75.8 ms · p95 108.9 ms · 0 errors",
            "2 replicas (Nginx least_conn) → avg 65.0 ms · 0 errors",
            "~14% average latency improvement from scale-out",
            "CPU autoscaler idle: docker CPU ~0–2% on light GETs (honest)",
        ],
        seconds=7,
    )
    slide(
        "CI/CD & ops",
        [
            "GitHub Actions: pytest + image build on every PR",
            "Deploy only on push to main via self-hosted runner",
            "compose up without -v → data preserved; health-gated rollback",
            "CarePulse.exe starts stack, health-checks, opens browser",
        ],
        seconds=6,
    )
    slide(
        "Thanks",
        [
            "Repo: CarePulse-EHR-Cloud-Infrastructure",
            "Local demo only — not for clinical use",
        ],
        seconds=4,
    )

    # Build concat list
    files = sorted(FRAMES.glob("*.png"))
    list_path = OUT_DIR / "concat.txt"
    lines = []
    for png in files:
        meta = json.loads(png.with_suffix(".json").read_text(encoding="utf-8"))
        # ffmpeg concat demuxer
        lines.append(f"file '{png.as_posix()}'")
        lines.append(f"duration {meta['seconds']}")
    if files:
        lines.append(f"file '{files[-1].as_posix()}'")
    list_path.write_text("\n".join(lines), encoding="utf-8")

    mp4 = OUT_DIR / "carepulse-demo.mp4"
    thumb = OUT_DIR / "carepulse-demo-thumb.jpg"
    cmd = [
        FFMPEG,
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(list_path),
        "-vf",
        "fps=30,format=yuv420p",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "-crf",
        "28",
        str(mp4),
    ]
    print("Running", " ".join(cmd))
    subprocess.check_call(cmd)
    subprocess.check_call([FFMPEG, "-y", "-i", str(mp4), "-ss", "00:00:02", "-vframes", "1", str(thumb)])
    print("Wrote", mp4, "size_mb", round(mp4.stat().st_size / 1e6, 2))
    print("Wrote", thumb)


if __name__ == "__main__":
    main()
