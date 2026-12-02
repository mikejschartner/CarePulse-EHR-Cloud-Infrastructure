"""Record a genuine Playwright screen capture of CarePulse workflows + overlay captions via FFmpeg.

Produces docs/demo/carepulse-demo.mp4 and carepulse-demo-thumb.jpg (replaces prior montage).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "demo"
RAW_DIR = OUT_DIR / "raw_record"
OUT_DIR.mkdir(parents=True, exist_ok=True)
if RAW_DIR.exists():
    shutil.rmtree(RAW_DIR)
RAW_DIR.mkdir(parents=True, exist_ok=True)

BASE = "http://127.0.0.1:8080"
PASSWORD = "CarePulseDemo2026!"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd[:6]), "...")
    subprocess.run(cmd, check=True)


def caption_file(segments: list[tuple[float, float, str]], path: Path) -> None:
    # WebVTT for soft burn
    lines = ["WEBVTT", ""]
    for i, (start, end, text) in enumerate(segments, 1):
        def ts(s: float) -> str:
            h = int(s // 3600)
            m = int((s % 3600) // 60)
            sec = s % 60
            return f"{h:02d}:{m:02d}:{sec:06.3f}".replace(".", ",")

        lines.append(str(i))
        lines.append(f"{ts(start).replace(',', '.')} --> {ts(end).replace(',', '.')}")
        lines.append(text)
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    segments: list[tuple[float, float, str]] = []
    t0 = time.time()

    def mark(text: str, hold: float = 4.0):
        start = time.time() - t0
        segments.append((start, start + hold, text))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(RAW_DIR),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()

        mark("CarePulse EHR — local cloud portfolio lab (fictional data)")
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_timeout(2000)

        mark("Physician login — JWT session against FastAPI")
        page.fill("#login-email", "elena.carter@example.test")
        page.fill("#login-password", PASSWORD)
        page.click("button.login-submit")
        page.wait_for_timeout(3000)

        mark("Clinical UI backed by PostgreSQL (not mock localStorage)")
        for label in ("Patients", "Messages", "Records", "Appointments"):
            loc = page.get_by_text(label, exact=True)
            if loc.count():
                loc.first.click()
                page.wait_for_timeout(1800)

        # messages
        if page.get_by_text("Messages", exact=True).count():
            page.get_by_text("Messages", exact=True).first.click()
            page.wait_for_timeout(1500)
            mark("Doctor–patient messaging persisted in Postgres")
            # try send if composer exists
            if page.locator("textarea, #message-text, [name=message]").count():
                box = page.locator("textarea, #message-text, [name=message]").first
                box.fill("Demo: fictional follow-up about tomorrow’s visit.")
                if page.locator("button:has-text('Send')").count():
                    page.locator("button:has-text('Send')").first.click()
                page.wait_for_timeout(2000)

        page.click("[data-action=logout]")
        page.wait_for_selector("#login-form")
        page.wait_for_timeout(1000)

        mark("Administrator login — lab controls + live diagnostics")
        page.fill("#login-email", "admin@example.test")
        page.fill("#login-password", PASSWORD)
        page.click("button.login-submit")
        page.wait_for_timeout(2500)

        if page.locator("[data-action='go:diagnostics']").count():
            page.click("[data-action='go:diagnostics']")
            page.wait_for_timeout(2500)
            mark("Diagnostics: real Docker service health + container stats")

        if page.locator("[data-action='go:operations']").count():
            page.click("[data-action='go:operations']")
            page.wait_for_timeout(2000)

        mark("CPU-stress workload — measures latency, CPU, replicas")
        # set workload if select present
        if page.locator("#workload").count():
            page.select_option("#workload", "CPU stress autoscaling")
        if page.locator("#duration").count():
            try:
                page.select_option("#duration", "30")
            except Exception:
                pass
        if page.locator("[data-action='starttest']").count():
            page.click("[data-action='starttest']")
            page.wait_for_timeout(22000)
            mark("Live metrics while traffic runs (history saved to DB)")
            if page.locator("[data-action='stoptest']").count():
                page.click("[data-action='stoptest']")
                page.wait_for_timeout(2000)

        if page.locator("[data-action='go:history']").count():
            page.click("[data-action='go:history']")
            page.wait_for_timeout(3000)
            mark("Saved performance reports for comparison")

        page.wait_for_timeout(2000)
        mark("Kubernetes HPA verified separately on kind (see benchmarks)")
        page.wait_for_timeout(3000)

        context.close()
        browser.close()

    # Find recorded webm
    videos = list(RAW_DIR.glob("*.webm"))
    if not videos:
        raise SystemExit("No Playwright video produced")
    raw = videos[0]
    print("raw video", raw, "size", raw.stat().st_size)

    vtt = RAW_DIR / "captions.vtt"
    caption_file(segments, vtt)

    # Burn captions + compress to mp4
    mp4 = OUT_DIR / "carepulse-demo.mp4"
    # escape path for ffmpeg subtitles filter on Windows
    vtt_esc = str(vtt).replace("\\", "/").replace(":", "\\:")
    run(
        [
            FFMPEG,
            "-y",
            "-i",
            str(raw),
            "-vf",
            f"subtitles='{vtt_esc}':force_style='Fontsize=18,PrimaryColour=&H00FFFFFF&,OutlineColour=&H0016495E&,BorderStyle=3,Outline=1,Shadow=0'",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "28",
            "-pix_fmt",
            "yuv420p",
            "-an",
            "-movflags",
            "+faststart",
            str(mp4),
        ]
    )

    thumb = OUT_DIR / "carepulse-demo-thumb.jpg"
    run([FFMPEG, "-y", "-ss", "8", "-i", str(mp4), "-frames:v", "1", "-q:v", "3", str(thumb)])

    meta = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source": "playwright chromium record_video (live UI)",
        "mp4": str(mp4.relative_to(ROOT)),
        "thumb": str(thumb.relative_to(ROOT)),
        "bytes": mp4.stat().st_size,
        "captions": segments,
    }
    (OUT_DIR / "demo_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("Wrote", mp4, mp4.stat().st_size, "bytes")
    print("Wrote", thumb)


if __name__ == "__main__":
    main()
