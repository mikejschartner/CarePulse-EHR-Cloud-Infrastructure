"""
CarePulse.exe launcher — starts local Docker Compose stack, waits for health, opens browser.
Fictional local demo only. Not HIPAA compliant. Not for clinical use.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, scrolledtext

APP_URL = "http://localhost:8080"
HEALTH_URL = "http://localhost:8080/api/health"
COMPOSE_SERVICES = ["db", "api", "controller", "nginx", "prometheus"]


def repo_root() -> Path:
    # PyInstaller onefile extracts to _MEIPASS; prefer adjacent to exe, else parent of launcher/
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


ROOT = repo_root()
COMPOSE_FILE = ROOT / "docker-compose.yml"


class LauncherApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("CarePulse EHR Launcher")
        self.root.geometry("640x420")
        self.root.minsize(520, 360)
        self.proc_lock = threading.Lock()
        self.running = False

        header = tk.Label(self.root, text="CarePulse EHR", font=("Segoe UI", 16, "bold"), fg="#16495d")
        header.pack(pady=(12, 2))
        sub = tk.Label(
            self.root,
            text="Local portfolio demo · fictional data · not HIPAA / not production",
            font=("Segoe UI", 9),
            fg="#536679",
        )
        sub.pack()

        self.log = scrolledtext.ScrolledText(self.root, height=16, font=("Consolas", 9))
        self.log.pack(fill=tk.BOTH, expand=True, padx=12, pady=10)

        bar = tk.Frame(self.root)
        bar.pack(fill=tk.X, padx=12, pady=(0, 12))
        self.btn_start = tk.Button(bar, text="Start", width=12, command=self.start_async)
        self.btn_restart = tk.Button(bar, text="Restart", width=12, command=self.restart_async, state=tk.DISABLED)
        self.btn_stop = tk.Button(bar, text="Clean shutdown", width=14, command=self.stop_async, state=tk.DISABLED)
        self.btn_open = tk.Button(bar, text="Open browser", width=12, command=lambda: webbrowser.open(APP_URL))
        self.btn_start.pack(side=tk.LEFT, padx=4)
        self.btn_restart.pack(side=tk.LEFT, padx=4)
        self.btn_stop.pack(side=tk.LEFT, padx=4)
        self.btn_open.pack(side=tk.RIGHT, padx=4)

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.write("Ready. Click Start to check dependencies and bring up the stack.")
        self.write(f"Project root: {ROOT}")

    def write(self, msg: str) -> None:
        def _():
            self.log.insert(tk.END, msg + "\n")
            self.log.see(tk.END)

        self.root.after(0, _)

    def run_cmd(self, args: list[str], timeout: int | None = None) -> tuple[int, str]:
        try:
            proc = subprocess.run(
                args,
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            out = (proc.stdout or "") + (proc.stderr or "")
            return proc.returncode, out
        except FileNotFoundError:
            return 127, f"Command not found: {args[0]}"
        except subprocess.TimeoutExpired:
            return 124, "Command timed out"

    def check_deps(self) -> bool:
        self.write("Checking Docker…")
        if not shutil.which("docker"):
            self.write("ERROR: Docker is not installed or not on PATH.")
            messagebox.showerror("Missing dependency", "Install Docker Desktop, then retry.")
            return False
        code, out = self.run_cmd(["docker", "version"], timeout=30)
        if code != 0:
            self.write(out)
            self.write("ERROR: Docker daemon not reachable. Start Docker Desktop.")
            messagebox.showerror("Docker not running", "Start Docker Desktop and wait until it is ready.")
            return False
        code, out = self.run_cmd(["docker", "compose", "version"], timeout=20)
        if code != 0:
            self.write(out)
            self.write("ERROR: Docker Compose v2 is required.")
            return False
        if not COMPOSE_FILE.exists():
            self.write(f"ERROR: Missing {COMPOSE_FILE}")
            return False
        env = ROOT / ".env"
        if not env.exists():
            example = ROOT / ".env.example"
            if example.exists():
                shutil.copy(example, env)
                self.write("Created .env from .env.example")
            else:
                env.write_text("JWT_SECRET=local-dev-change-me-carepulse-2026-portfolio\n", encoding="utf-8")
                self.write("Created default .env")
        self.write("Dependencies OK.")
        return True

    def compose(self, *args: str, timeout: int = 600) -> tuple[int, str]:
        return self.run_cmd(["docker", "compose", "-f", str(COMPOSE_FILE), *args], timeout=timeout)

    def wait_health(self, timeout: int = 180) -> bool:
        import urllib.request

        self.write("Waiting for health…")
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(HEALTH_URL, timeout=3) as resp:
                    if resp.status == 200:
                        self.write("Health check passed.")
                        return True
            except Exception:
                pass
            time.sleep(2)
            self.write("…still starting")
        return False

    def start_async(self) -> None:
        threading.Thread(target=self.start, daemon=True).start()

    def start(self) -> None:
        with self.proc_lock:
            self.btn_start.configure(state=tk.DISABLED)
            if not self.check_deps():
                self.btn_start.configure(state=tk.NORMAL)
                return
            self.write("Building and starting containers (first run may take several minutes)…")
            code, out = self.compose("up", "-d", "--build", *COMPOSE_SERVICES)
            self.write(out[-4000:] if len(out) > 4000 else out)
            if code != 0:
                self.write("ERROR: compose up failed.")
                messagebox.showerror("Startup failed", "Docker Compose failed. See log for details.")
                self.btn_start.configure(state=tk.NORMAL)
                return
            if not self.wait_health():
                self.write("ERROR: services did not become healthy in time.")
                messagebox.showerror("Health check failed", "Containers started but /api/health did not respond.")
                self.btn_start.configure(state=tk.NORMAL)
                return
            self.running = True
            self.btn_restart.configure(state=tk.NORMAL)
            self.btn_stop.configure(state=tk.NORMAL)
            self.write(f"Opening {APP_URL}")
            webbrowser.open(APP_URL)
            self.write("Database volume is preserved across restarts (patient records & test history).")

    def restart_async(self) -> None:
        threading.Thread(target=self.restart, daemon=True).start()

    def restart(self) -> None:
        with self.proc_lock:
            self.write("Restarting services…")
            code, out = self.compose("restart", *COMPOSE_SERVICES, timeout=180)
            self.write(out[-2000:])
            if self.wait_health(90):
                webbrowser.open(APP_URL)
                self.write("Restart complete.")
            else:
                messagebox.showerror("Restart", "Health check failed after restart.")

    def stop_async(self) -> None:
        threading.Thread(target=self.stop, daemon=True).start()

    def stop(self, silent: bool = False) -> None:
        with self.proc_lock:
            self.write("Clean shutdown (keeping volumes)…")
            code, out = self.compose("stop", timeout=180)
            self.write(out[-2000:])
            self.running = False
            self.btn_start.configure(state=tk.NORMAL)
            self.btn_restart.configure(state=tk.DISABLED)
            self.btn_stop.configure(state=tk.DISABLED)
            if not silent:
                self.write("Stopped. Data volumes retained.")

    def on_close(self) -> None:
        if self.running:
            if messagebox.askyesno("Quit", "Stop CarePulse containers before exiting?"):
                self.stop(silent=True)
        self.root.destroy()

    def mainloop(self) -> None:
        self.root.mainloop()


def main() -> None:
    # Ensure working directory is repo root for relative assets when frozen next to project
    os.chdir(ROOT)
    LauncherApp().mainloop()


if __name__ == "__main__":
    main()
