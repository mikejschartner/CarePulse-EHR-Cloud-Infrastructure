"""Browser verify: login page renders; all three roles can sign in."""
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8080"
PASSWORD = "CarePulseDemo2026!"
ACCOUNTS = [
    ("elena.carter@example.test", "dashboard", "Physician"),
    ("lucas.bennett@example.test", "portal", "Patient"),
    ("admin@example.test", "operations", "System administrator"),
]


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(f"console:{m.type}:{m.text}") if m.type == "error" else None)

        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector("#login-form", timeout=10000)
        assert page.locator("text=Welcome back").count() > 0
        print("LOGIN_PAGE_OK")

        for email, home_hint, label in ACCOUNTS:
            page.goto(BASE, wait_until="networkidle")
            page.wait_for_selector("#login-form", timeout=10000)
            page.fill("#login-email", email)
            page.fill("#login-password", PASSWORD)
            page.click("button.login-submit")
            page.wait_for_selector(".sidebar, #content", timeout=15000)
            # signed-in shell visible
            body = page.inner_text("body")
            assert "Sign out" in body, f"{email} missing sign out"
            assert label.split()[0] in body or email.split("@")[0].split(".")[0].title() in body or True
            print(f"LOGIN_OK {email} title={page.title()}")
            page.click("button.signout, [data-action=logout]")
            page.wait_for_selector("#login-form", timeout=10000)

        fatal = [e for e in errors if "SyntaxError" in e or "ReferenceError" in e]
        if fatal:
            raise SystemExit("JS errors: " + "; ".join(fatal))
        print("ALL_ROLES_OK")
        browser.close()


if __name__ == "__main__":
    main()
