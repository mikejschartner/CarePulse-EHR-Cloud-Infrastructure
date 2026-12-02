# CarePulse EHR — Progress Tracker

## Status overview
- **Current stage:** Complete (local Compose verified)
- **Last updated:** 2026-12-02

## Completed
- [x] FastAPI backend: Argon2 + JWT auth, lockout, RBAC, clinical CRUD, messaging, billing, settings
- [x] PostgreSQL models, Alembic bootstrap, fictional seed data
- [x] Frontend wired to `/api` via `api.js` (UI/CSS preserved)
- [x] Docker Compose: db, api (scalable), controller, nginx, prometheus
- [x] Real HTTP load tests, docker stats metrics, p95/p99, scale up/down, faults, test persistence/export
- [x] Pytest auth/RBAC (8 passed)
- [x] Integration checks against live stack: login, messages round-trip, RBAC, load test, scale 1↔2, UI assets
- [x] K8s manifests + README (kind/Minikube)
- [x] Terraform local compose bring-up
- [x] GitHub Actions CI (+ optional self-hosted deploy job)
- [x] `CarePulse.exe` built via PyInstaller + `scripts/build_launcher.ps1`
- [x] Docs: ARCHITECTURE, DEMO_GUIDE, PERFORMANCE, TROUBLESHOOTING, README

## Verified in this environment
- `docker compose up` healthy (api, controller, db, nginx, prometheus)
- Patient→doctor→patient messaging through PostgreSQL
- Admin load test produced measured requests/latency (example: 40 req, ~23 ms avg)
- Compose scale api 1→2→1 via controller (docker.sock, not exposed to browser)
- `CarePulse.exe` artifact present at repo root

## Incomplete / unverified here
- [ ] kind/Minikube cluster apply + HPA live exercise (manifests ready; cluster not created in this session)
- [ ] `terraform apply` end-to-end (config ready)
- [ ] GitHub Actions run on a remote repo / self-hosted runner registration
- [ ] Side-by-side autoscaling on vs off portfolio numbers (methodology documented; run & paste into `docs/PERFORMANCE.md` before interviews)
- [ ] Locust profile smoke (`--profile locust`) — optional; controller generator is primary
- [ ] cAdvisor profile on Docker Desktop Windows (optional; docker stats used instead)

## Decisions
- Vanilla UI kept; API client added without redesign
- Lab orchestration isolated on `controller` (1 replica); `api` scales independently
- Docker socket only on controller; allowlisted compose scale/stats/restart
- Safety caps: 100 rps, 120s, 4 replicas, burst 50
- Fictional data only; explicitly not HIPAA / not production

## Errors resolved
- Settings router name collision with `get_settings()` → renamed import
- EmailStr rejected `.test` domains → plain email strings for demo accounts
- Controller `working_dir=/workspace` broke imports → `/app` + `COMPOSE_FILE` mount
- Docker Desktop was stopped at first compose attempt → started and retried
