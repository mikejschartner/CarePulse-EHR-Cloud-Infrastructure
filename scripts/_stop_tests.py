import json
import urllib.request

B = "http://127.0.0.1:8080"


def api(m, p, t=None, b=None):
    h = {"Content-Type": "application/json"}
    if t:
        h["Authorization"] = "Bearer " + t
    d = None if b is None else json.dumps(b).encode()
    req = urllib.request.Request(B + p, data=d, headers=h, method=m)
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode() or "{}")


tok = api("POST", "/api/auth/login", b={"email": "admin@example.test", "password": "CarePulseDemo2026!"})[
    "access_token"
]
tests = api("GET", "/api/tests", tok)
for t in tests[:8]:
    print(t["id"][:8], t["status"], t.get("workload"), t.get("peakReplicas"), t.get("total"))
    if t["status"] == "Running":
        api("POST", f"/api/tests/{t['id']}/stop", tok)
        print("stopped")
print("done")
