"""Auth and RBAC tests (SQLite-friendly overrides via env before import)."""
import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["JWT_SECRET"] = "test-secret"
os.environ["ENABLE_LAB"] = "false"
os.environ["DOCKER_ENABLED"] = "false"

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.seed import seed_all

engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(bind=engine)
with TestingSession() as db:
    seed_all(db)


def override_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_db
client = TestClient(app)


def login(email: str, password: str = "CarePulseDemo2026!"):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    return r


def test_login_success():
    r = login("elena.carter@example.test")
    assert r.status_code == 200
    assert r.json()["user"]["role"] == "doctor"
    assert r.json()["access_token"]


def test_login_failure():
    r = login("elena.carter@example.test", "wrong")
    assert r.status_code == 401


def test_patient_cannot_list_all_patients():
    tok = login("lucas.bennett@example.test").json()["access_token"]
    r = client.get("/api/patients", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 403


def test_patient_sees_own_records():
    tok = login("lucas.bennett@example.test").json()["access_token"]
    r = client.get("/api/me/records", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200
    assert all(x["patient"] == "10045872" for x in r.json())


def test_admin_cannot_read_clinical_patients():
    tok = login("admin@example.test").json()["access_token"]
    r = client.get("/api/patients", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 403


def test_doctor_can_list_patients():
    tok = login("elena.carter@example.test").json()["access_token"]
    r = client.get("/api/patients", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200
    assert len(r.json()) >= 5


def test_message_roundtrip():
    ptok = login("lucas.bennett@example.test").json()["access_token"]
    dtok = login("elena.carter@example.test").json()["access_token"]
    r = client.post(
        "/api/messages",
        headers={"Authorization": f"Bearer {ptok}"},
        json={"text": "Hello doctor from test"},
    )
    assert r.status_code == 200
    inbox = client.get("/api/messages", headers={"Authorization": f"Bearer {dtok}"})
    assert any(m["text"] == "Hello doctor from test" for m in inbox.json()["portal"])
    client.post(
        "/api/messages",
        headers={"Authorization": f"Bearer {dtok}"},
        json={"text": "Hello patient reply"},
    )
    pinbox = client.get("/api/messages", headers={"Authorization": f"Bearer {ptok}"})
    assert any(m["text"] == "Hello patient reply" for m in pinbox.json()["portal"])


def test_unauthenticated():
    fresh = TestClient(app)
    assert fresh.get("/api/patients").status_code == 401
