"""Standalone Locust scenarios for CarePulse (optional profile). Primary load uses the controller HTTP generator."""
from locust import HttpUser, between, task


class CarePulseUser(HttpUser):
    wait_time = between(0.1, 0.5)

    def on_start(self):
        r = self.client.post(
            "/api/auth/login",
            json={"email": "elena.carter@example.test", "password": "CarePulseDemo2026!"},
        )
        if r.status_code == 200:
            self.token = r.json().get("access_token")
        else:
            self.token = None

    @property
    def headers(self):
        return {"Authorization": f"Bearer {self.token}"} if getattr(self, "token", None) else {}

    @task(3)
    def health(self):
        self.client.get("/api/health")

    @task(2)
    def patients(self):
        self.client.get("/api/patients", headers=self.headers)

    @task(2)
    def appointments(self):
        self.client.get("/api/appointments", headers=self.headers)

    @task(1)
    def records(self):
        self.client.get("/api/records", headers=self.headers)
