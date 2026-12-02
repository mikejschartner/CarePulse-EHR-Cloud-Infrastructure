"""CarePulse EHR API — local portfolio demonstration (not HIPAA / not production)."""
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import appointments, auth, billing, lab, load, messages, patients, records, security_audit
from app.routers import settings as settings_router
from app.seed import seed_all
from app.services.fault_state import apply_fault_effects, get_fault

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("carepulse")
settings = get_settings()

REQUESTS = Counter("carepulse_http_requests_total", "HTTP requests", ["method", "endpoint", "status"])
LATENCY = Histogram("carepulse_http_request_duration_seconds", "Request latency", ["endpoint"])


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables then seed (Alembic also used in compose; create_all is a safe bootstrap)
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()
    try:
        seed_all(db)
    finally:
        db.close()
    logger.info("CarePulse API ready (local demo)")
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan, docs_url="/api/docs", redoc_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def metrics_and_faults(request: Request, call_next):
    path = request.url.path
    # Skip fault injection for health/metrics/prometheus to allow recovery checks
    inject = path.startswith("/api/") and path not in {"/api/health", "/api/metrics", "/api/prometheus"} and not path.startswith("/api/auth/demo")
    # Still allow login without DB-unavailable killing auth for admin recovery; apply selectively
    if inject and get_fault() != "None":
        # Do not block auth logout/login completely on DB unavailable — still simulate for clinical paths
        clinical = any(
            path.startswith(p)
            for p in ("/api/patients", "/api/records", "/api/appointments", "/api/messages", "/api/me", "/api/billing")
        )
        if clinical or path.startswith("/api/tests") or path == "/api/health":
            try:
                apply_fault_effects()
            except Exception as exc:
                # FastAPI HTTPException from fault_state
                from fastapi.responses import JSONResponse
                from fastapi import HTTPException

                if isinstance(exc, HTTPException):
                    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
                raise

    start = time.perf_counter()
    response: Response = await call_next(request)
    elapsed = time.perf_counter() - start
    endpoint = path if path.startswith("/api/") else "other"
    REQUESTS.labels(request.method, endpoint, str(response.status_code)).inc()
    LATENCY.labels(endpoint).observe(elapsed)
    return response


app.include_router(auth.router)
app.include_router(patients.router)
app.include_router(records.router)
app.include_router(appointments.router)
app.include_router(messages.router)
app.include_router(billing.router)
app.include_router(settings_router.router)
app.include_router(security_audit.router)
app.include_router(load.router)

# Lab/infrastructure routes only on the controller service (ENABLE_LAB=true)
if settings.enable_lab:
    app.include_router(lab.router)
else:
    # API replicas still need a public health endpoint (defined in lab router otherwise)
    @app.get("/api/health")
    def api_health():
        from app.services.fault_state import get_fault

        return {"status": "ok", "service": "carepulse-api", "fault": get_fault()}


@app.get("/api/prometheus")
def prometheus_metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
