# CarePulse EHR — Architecture

Fictional local portfolio system. **Not HIPAA compliant. Not production-ready.**

## Request flow

```
Browser (carepulse-ui)
    │  HTTP :8080
    ▼
Nginx (static UI + reverse proxy + least_conn LB)
    ├─ /api/tests|metrics|lab|faults|scaling|recovery|logs|prometheus → controller (1 replica)
    └─ /api/* clinical & auth → api (N replicas, Docker Compose scale / K8s HPA)
            │
            ▼
        PostgreSQL (named volume carepulse_pg)
```

Prometheus scrapes `/api/prometheus` from api and controller. The controller mounts the Docker socket **internally** to scale the `api` service and read `docker stats`. The browser never receives the socket or arbitrary shell commands.

## Why each technology

| Piece | Purpose |
|---|---|
| FastAPI | Typed REST API, dependency-injected RBAC |
| PostgreSQL + SQLAlchemy + Alembic | Persistent patients, messages, lab settings, performance tests |
| JWT + Argon2 | Stateless sessions + modern password hashing |
| Docker Compose | $0 local multi-service runtime |
| Nginx | UI hosting, path routing, load balancing across API replicas |
| Locust | Optional standalone HTTP load tool (`--profile locust`); primary lab uses controller HTTP generator for bounded, measurable runs |
| Prometheus | Real scrape metrics from the app |
| kind + HPA | Real autoscaling proof (verified 1→4→1 on CPU stress) |
| Terraform | Live optional apply + isolated `terraform/sandbox` (safe verify) |
| GitHub Actions | Pytest + image build; self-hosted deploy; `workflow_dispatch` fallback |
| PyInstaller | Single `CarePulse.exe` operator UX on Windows |

## Authentication & security

1. Passwords hashed with Argon2id (`argon2-cffi`).
2. Login issues a JWT; also sets HttpOnly cookie `carepulse_token`.
3. Failed logins are counted in PostgreSQL; lockout after 5 failures / 30 seconds.
4. Role checks on every router (`doctor` / `patient` / `admin`).
5. Patients only access `/api/me/*` and own `patient_id` rows; identity comes from the token, not client-supplied IDs for authorization.
6. Admin-only infrastructure: tests, scaling, faults, recovery, audit log.
7. Fault injection is an allowlist written to a shared volume file read by API replicas.
8. Safety caps: max RPS 100, duration 120s, replicas 4, concurrent in-flight burst 50.
9. Secrets live in `.env` (gitignored).

## Database persistence

Named Docker volume `carepulse_pg` stores PostgreSQL data. Stopping containers or restarting via the launcher **keeps** patients, messages, settings, and performance test history. Only `docker compose down -v` destroys it.

## Autoscaling

Compose lab: controller polls CPU via `docker stats`, scales `api` with `docker compose --scale` when auto mode is on, respecting min/max/target/cooldown from `lab_settings`.

Kubernetes: `HorizontalPodAutoscaler` on the api Deployment (CPU 65%, 1–4 pods).

## CI/CD

`CI` workflow runs pytest, builds the API image, validates compose. A `deploy-local` job targets a self-hosted runner labeled `carepulse-local` for trusted home-lab deploys without cloud spend.

## AWS migration path (future)

Map Compose services to ECS/Fargate or EKS, RDS Postgres, ALB instead of Nginx, CloudWatch/AMP instead of local Prometheus, Secrets Manager for JWT, and WAF/private subnets. Keep the same API contracts; replace `docker_ops` with cloud autoscaling APIs. Still requires a full HIPAA program before any real PHI.
