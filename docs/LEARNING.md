# CarePulse — technical learning guide

AI-assisted cloud engineering lab with **fictional** healthcare data. Not HIPAA. Not production.

## Request flow

1. Browser loads static UI from Nginx (`carepulse-ui`).
2. `api.js` calls `/api/*` with Bearer JWT.
3. Nginx splits traffic:
   - Clinical/auth → `api` upstream (`least_conn` across replicas)
   - Lab/metrics/tests → single `controller`
4. API/controller use SQLAlchemy → PostgreSQL (`carepulse_pg` volume).
5. Prometheus scrapes `/api/prometheus`.

## Container networking

Compose network `carepulse`: services resolve by name (`db`, `api`, `nginx`). Host reaches the app only via published ports `8080` (app) and `9090` (Prometheus). Controller talks to the Docker engine through a **mounted socket used only inside that container** — never returned to the browser.

## Persistence

Named volume `carepulse_pg` keeps patients, messages, lab settings, and performance tests across `compose stop` / launcher shutdown. `compose down -v` destroys it (destructive).

## Authentication

Argon2id hashes at rest. Login returns JWT (+ HttpOnly cookie). Dependencies enforce roles. Patients are scoped by `user.patient_id` from the token. Failed logins are stored; 5 failures → 30s lockout. Audit events omit passwords and message bodies.

## Load balancing & scaling

Nginx `least_conn` spreads clinical requests. Controller scales the `api` service with allowlisted `docker compose --scale` based on measured `docker stats` CPU when auto mode is on (min/max/target/cooldown from DB). Manual mode requires admin action.

## Monitoring & faults

Live metrics come from the running test sampler + docker stats. Faults write an allowlisted value to a shared volume file read by API replicas (delay / DB errors). Recovery restarts allowlisted services and clears the fault.

## CI/CD

`validate` on GitHub-hosted runners (pytest + image build). `deploy` runs **only** on `push` to `main` on a self-hosted runner labeled `carepulse-local` — PRs never deploy. Failed validate blocks deploy. Deploy uses `compose up` **without** `-v` so data survives. Failed health check triggers rollback compose up + history note.

## Problems we hit (real)

| Problem | Cause | Fix |
|---|---|---|
| `Settings` has no `router` | Imported settings module overwritten by `get_settings()` | `settings_router` alias |
| Login 422 on `.test` emails | EmailStr validation | Plain `str` emails for demo |
| Controller `No module named app` | `working_dir=/workspace` | `/app` + `COMPOSE_FILE` mount |
| Docker pipe missing | Desktop not running | Start Docker Desktop |
| Scale from container | Need compose file + project + sock | Mounted sock + compose YAML |

## AWS migration (future)

| Local | AWS |
|---|---|
| Compose services | ECS/Fargate or EKS |
| Postgres volume | RDS PostgreSQL |
| Nginx | ALB |
| Prometheus | AMP / CloudWatch |
| `.env` JWT | Secrets Manager |
| Controller docker.sock scale | Service autoscaling / HPA |

Still requires a full compliance program before real PHI.
