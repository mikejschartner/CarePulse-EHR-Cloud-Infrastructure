"""Assemble Playwright UI recording + live HPA kubectl evidence frames into final MP4."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "demo"
HPA_DIR = OUT_DIR / "hpa_frames"
# Prefer local temp to avoid OneDrive file locks on delete/rename
STAGING = Path(os.environ.get("TEMP", str(ROOT))) / f"carepulse_demo_{int(time.time())}"
RAW_DIR = STAGING / "raw_record"
WORK = STAGING / "assemble"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
BASE = "http://127.0.0.1:8080"
PASSWORD = "CarePulseDemo2026!"


def run(cmd):
    print("+", " ".join(str(c) for c in cmd[:8]))
    subprocess.run(cmd, check=True)


def record_ui() -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 720},
            record_video_dir=str(RAW_DIR),
            record_video_size={"width": 1280, "height": 720},
        )
        page = context.new_page()
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_timeout(4000)
        page.fill("#login-email", "elena.carter@example.test")
        page.fill("#login-password", PASSWORD)
        page.click("button.login-submit")
        page.wait_for_timeout(5000)
        for label in ("Patients", "Messages", "Medical Records", "Records", "Appointments"):
            loc = page.get_by_role("button", name=label)
            if not loc.count():
                loc = page.get_by_text(label, exact=True)
            if loc.count():
                loc.first.click()
                page.wait_for_timeout(3500)
        # message send attempt
        if page.locator("textarea").count():
            page.locator("textarea").first.fill("Live demo: fictional visit follow-up.")
            if page.get_by_role("button", name="Send").count():
                page.get_by_role("button", name="Send").first.click()
            page.wait_for_timeout(4000)
        page.click("[data-action=logout]")
        page.wait_for_selector("#login-form")
        page.wait_for_timeout(2000)
        page.fill("#login-email", "lucas.bennett@example.test")
        page.fill("#login-password", PASSWORD)
        page.click("button.login-submit")
        page.wait_for_timeout(6000)
        page.click("[data-action=logout]")
        page.wait_for_selector("#login-form")
        page.wait_for_timeout(2000)
        page.fill("#login-email", "admin@example.test")
        page.fill("#login-password", PASSWORD)
        page.click("button.login-submit")
        page.wait_for_timeout(5000)
        if page.locator("[data-action='go:diagnostics']").count():
            page.click("[data-action='go:diagnostics']")
            page.wait_for_timeout(8000)
        if page.locator("[data-action='go:operations']").count():
            page.click("[data-action='go:operations']")
            page.wait_for_timeout(4000)
        if page.locator("#workload").count():
            page.select_option("#workload", label="CPU stress autoscaling")
        if page.locator("#duration").count():
            try:
                page.select_option("#duration", "60")
            except Exception:
                pass
        if page.locator("[data-action=rate\\:50]").count():
            page.click("[data-action=rate\\:50]")
        elif page.locator("button:has-text('Moderate')").count():
            page.locator("button:has-text('Moderate')").first.click()
        if page.locator("[data-action='starttest']").count():
            page.click("[data-action='starttest']")
            # Hold on live metrics while traffic runs (~70s of real UI)
            page.wait_for_timeout(70000)
            if page.locator("[data-action='stoptest']").count():
                page.click("[data-action='stoptest']")
                page.wait_for_timeout(3000)
        if page.locator("[data-action='go:history']").count():
            page.click("[data-action='go:history']")
            page.wait_for_timeout(8000)
        if page.locator("[data-action='go:diagnostics']").count():
            page.click("[data-action='go:diagnostics']")
            page.wait_for_timeout(5000)
        context.close()
        browser.close()
    vids = list(RAW_DIR.glob("*.webm"))
    if not vids:
        raise SystemExit("no ui video")
    return vids[0]


def png_to_clip(png: Path, seconds: float, out: Path):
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


def title_card(text: str, path: Path):
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1280, 720), "#F6F8FA")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 1280, 90), fill="#16495E")
    try:
        f = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 34)
        f2 = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 22)
    except Exception:
        f = ImageFont.load_default()
        f2 = f
    d.text((40, 28), "CarePulse EHR — Live demonstration", fill="white", font=f)
    d.text((40, 200), text, fill="#16495E", font=f)
    d.text((40, 660), "Fictional data · Local lab · Not HIPAA · Not production", fill="#536679", font=f2)
    img.save(path)


def main():
    WORK.mkdir(parents=True, exist_ok=True)

    clips: list[Path] = []
    # intro
    intro = WORK / "intro.png"
    title_card("Real UI · Docker Compose · kind HPA · measured results", intro)
    c0 = WORK / "c00.mp4"
    png_to_clip(intro, 8, c0)
    clips.append(c0)

    print("Recording live UI...")
    ui_webm = record_ui()
    ui_mp4 = WORK / "ui.mp4"
    run(
        [
            FFMPEG,
            "-y",
            "-i",
            str(ui_webm),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "26",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(ui_mp4),
        ]
    )
    clips.append(ui_mp4)

    mid = WORK / "mid.png"
    title_card("Kubernetes Horizontal Pod Autoscaler on kind", mid)
    cmid = WORK / "cmid.mp4"
    png_to_clip(mid, 6, cmid)
    clips.append(cmid)

    hpa_files = sorted(HPA_DIR.glob("hpa_*.png"))
    for i, png in enumerate(hpa_files):
        out = WORK / f"hpa_{i:02d}.mp4"
        dur = 7.0 if "compare" in png.name or "before" in png.name or "after" in png.name else 5.0
        png_to_clip(png, dur, out)
        clips.append(out)

    end = WORK / "end.png"
    title_card("Benchmarks in docs/benchmarks · CI/CD on GitHub Actions", end)
    cend = WORK / "cend.mp4"
    png_to_clip(end, 8, cend)
    clips.append(cend)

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
            "27",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-an",
            str(final),
        ]
    )
    thumb = OUT_DIR / "carepulse-demo-thumb.jpg"
    run([FFMPEG, "-y", "-ss", "12", "-i", str(final), "-frames:v", "1", "-q:v", "3", str(thumb)])
    meta = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "kind": "live_playwright_ui + real_kubectl_hpa_frames",
        "bytes": final.stat().st_size,
        "clips": [c.name for c in clips],
    }
    (OUT_DIR / "demo_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("FINAL", final, final.stat().st_size)


if __name__ == "__main__":
    main()
