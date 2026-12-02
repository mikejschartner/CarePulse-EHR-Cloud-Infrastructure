"""Browser E2E: messaging, admin diagnostics, unauthorized rejection, persistence checks."""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8080"
PASSWORD = "CarePulseDemo2026!"


def api(method, path, token=None, body=None, expect_status=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode() or "{}"
            if expect_status and resp.status != expect_status:
                raise AssertionError(f"{method} {path} expected {expect_status} got {resp.status}")
            return resp.status, json.loads(raw) if raw.startswith("{") or raw.startswith("[") else raw
    except urllib.error.HTTPError as e:
        if expect_status and e.code == expect_status:
            return e.code, e.read().decode()
        raise


def login(email):
    _, data = api("POST", "/api/auth/login", body={"email": email, "password": PASSWORD})
    return data["access_token"]


def main():
    print("=== API security / persistence ===")
    # unauthorized
    try:
        api("GET", "/api/patients")
        raise SystemExit("expected 401 without token")
    except urllib.error.HTTPError as e:
        assert e.code in (401, 403), e.code
        print("UNAUTHORIZED_REJECTED", e.code)

    patient = login("lucas.bennett@example.test")
    doctor = login("elena.carter@example.test")
    admin = login("admin@example.test")

    # patient cannot hit admin lab
    try:
        api("GET", "/api/lab/settings", patient)
        raise SystemExit("patient should not read lab settings")
    except urllib.error.HTTPError as e:
        assert e.code == 403
        print("PATIENT_LAB_FORBIDDEN")

    # messaging round-trip
    status, inbox = api("GET", "/api/messages", doctor)
    assert status == 200 and isinstance(inbox, dict) and "threads" in inbox
    _, sent = api(
        "POST",
        "/api/messages",
        patient,
        {"text": "E2E check-in about fictional refill question."},
    )
    print("MESSAGE_SENT", sent.get("id") if isinstance(sent, dict) else sent)

    # create patient record as doctor (DB write)
    _, patients = api("GET", "/api/patients", doctor)
    pid = patients[0]["id"]
    _, rec = api(
        "POST",
        "/api/records",
        doctor,
        {
            "patient": pid,
            "type": "Visit note",
            "title": "E2E fictional visit",
            "note": "Fictional note for persistence verification.",
        },
    )
    rid = rec["id"]
    print("RECORD_CREATED", rid)

    # metrics live
    _, metrics = api("GET", "/api/metrics", admin)
    assert "replicas" in metrics and "services" in metrics
    print("METRICS_OK", "replicas=", metrics.get("replicas"), "orch=", metrics.get("orchestrator"))

    # fault + clear
    api("POST", "/api/faults", admin, {"fault": "API delay"})
    _, m2 = api("GET", "/api/metrics", admin)
    assert m2.get("fault") == "API delay"
    api("POST", "/api/faults", admin, {"fault": "None"})
    print("FAULT_INJECT_CLEAR_OK")

    print("=== Browser workflows ===")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(BASE, wait_until="networkidle")
        page.fill("#login-email", "admin@example.test")
        page.fill("#login-password", PASSWORD)
        page.click("button.login-submit")
        page.wait_for_selector("text=Sign out", timeout=20000)
        if page.locator("[data-action='go:diagnostics']").count():
            page.click("[data-action='go:diagnostics']")
            page.wait_for_timeout(1200)
        if page.locator("[data-action='go:operations']").count():
            page.click("[data-action='go:operations']")
        page.wait_for_timeout(1500)
        body = page.inner_text("body")
        assert "Sign out" in body
        print("ADMIN_UI_OK")

        page.click("[data-action=logout]")
        page.wait_for_selector("#login-form")
        page.fill("#login-email", "elena.carter@example.test")
        page.fill("#login-password", PASSWORD)
        page.click("button.login-submit")
        page.wait_for_timeout(2000)
        assert "Sign out" in page.inner_text("body")
        print("DOCTOR_UI_OK")
        browser.close()

    # persistence: record still there
    _, all_recs = api("GET", "/api/records", doctor)
    assert any(r.get("id") == rid for r in all_recs)
    print("DB_PERSISTENCE_OK", rid)
    print("E2E_ALL_OK")


if __name__ == "__main__":
    main()
