from pathlib import Path

p = Path(__file__).resolve().parents[1] / "carepulse-ui" / "app.js"
t = p.read_text(encoding="utf-8")
needle = "options(['Mixed clinical activity','Patient record lookups','Save medical records','Appointment requests']"
repl = "options(['Mixed clinical activity','Patient record lookups','Save medical records','Appointment requests','CPU stress autoscaling']"
if needle not in t:
    raise SystemExit("needle not found")
# replace all duration/workload option occurrences that match clinical list
count = t.count(needle)
p.write_text(t.replace(needle, repl), encoding="utf-8")
print(f"patched {count} occurrence(s)")
