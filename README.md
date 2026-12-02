# CarePulse EHR — Cloud Infrastructure, Automation & Reliability Engineering

Local **$0** cloud-engineering portfolio lab: a fictional EHR UI connected to a real FastAPI/PostgreSQL backend, Docker Compose orchestration, Nginx load balancing, measured performance testing, Prometheus monitoring, Kubernetes manifests, Terraform bring-up, and GitHub Actions CI/CD to a trusted self-hosted runner.

> **AI-assisted cloud engineering lab using entirely fictional healthcare data.**  
> **Not for clinical use. Not HIPAA compliant. Not production-ready.**

![Architecture](docs/architecture.svg)

## Demonstration

[Watch the demo video](docs/demo/carepulse-demo.mp4) · Thumbnail: `docs/demo/carepulse-demo-thumb.jpg`

The MP4 is a **live Playwright recording** of the running UI plus **real kubectl HPA evidence** captured from kind (not a screenshot montage).

## Quick start (Windows)

1. Install and start [Docker Desktop](https://www.docker.com/products/docker-desktop/).
2. Copy env: `copy .env.example .env`
3. Build launcher once: `powershell -ExecutionPolicy Bypass -File scripts\build_launcher.ps1`
4. Double-click **`CarePulse.exe`** (keep it beside `docker-compose.yml`).
5. Browser opens **http://localhost:8080** after health checks.

Or: `docker compose up -d --build db api controller nginx prometheus`

## Demo credentials

Password for all accounts: `CarePulseDemo2026!`

| Role | Email |
|---|---|
| Physician | elena.carter@example.test |
| Patient | lucas.bennett@example.test |
| Admin | admin@example.test |

## Stack & why it was chosen

| Technology | Role |
|---|---|
| FastAPI + Pytest | Typed APIs and automated auth/RBAC tests |
| PostgreSQL + SQLAlchemy + Alembic | Durable clinical + lab history |
| JWT + Argon2 | Stateless multi-replica auth + modern hashing |
| Docker Compose | Reproducible local multi-service runtime |
| Nginx | UI hosting + `least_conn` across API replicas |
| Controller service | Allowlisted load/scale/metrics (Docker sock never in browser) |
| Locust (optional profile) | Independent HTTP verification |
| Prometheus | Scrapes real app metrics |
| kind/Minikube manifests | HPA / orchestration path |
| Terraform | Local compose provisioning |
| GitHub Actions | Test → build → self-hosted deploy |
| PyInstaller | `CarePulse.exe` operator UX |

## Measured performance (this host)

### Kubernetes HPA (kind) — autoscaling requirement

**Controlled CPU-intensive benchmark** (`/api/load/cpu`, in-cluster load pods — not a light clinical GET mix):

| Mode | Peak replicas | Throughput | p95 latency |
|---|---:|---:|---:|
| HPA off (pinned 1) | 1 | 20.24 rps | 1401 ms |
| HPA on (1–4 @ 40% CPU) | 4 | **73.05 rps** | **607 ms** |

- Automatic replicas **1 → 4 → 1** under rising then falling load  
- **+260.9%** throughput · **−56.7%** p95 latency  
- Details: [docs/PERFORMANCE.md](docs/PERFORMANCE.md) · raw `docs/benchmarks/hpa_on_vs_off.json`

### Nginx capacity (Compose, light GET mix)

Identical **50 rps / 40s** mixed clinical workload: 1 replica **75.8 ms** avg → 2 replicas **65.0 ms** avg (~14%). Light GETs alone do not trip CPU autoscaling; use the **CPU stress autoscaling** workload or kind HPA.

## Security architecture

- Argon2 password hashes; JWT sessions; login lockout; role checks on every route  
- Patients scoped to their own `patient_id` from the token  
- Admin-only lab: traffic, scale, faults, recovery, audit  
- Secrets in `.env` (gitignored); local ports by default  
- Docker socket mounted only on the controller container  

## CI/CD

- PRs: pytest + image build on GitHub-hosted runners (**no** self-hosted execution)  
- Push to `main`: deploy on runner labels `self-hosted,carepulse-local,Windows`  
- `docker compose up` **without** `-v` preserves DB data  
- Failed health → rollback step  

See [docs/CICD.md](docs/CICD.md) and `scripts/setup_self_hosted_runner.ps1`.

## Docs

- [Architecture](docs/ARCHITECTURE.md) · [Learning guide](docs/LEARNING.md) · [Interview prep](docs/INTERVIEW_GUIDE.md)  
- [Performance](docs/PERFORMANCE.md) · [Demo script](docs/DEMO_GUIDE.md) · [Troubleshooting](docs/TROUBLESHOOTING.md)  
- [Kubernetes](k8s/README.md) · [Terraform](terraform/README.md) · [PROGRESS](PROGRESS.md)

## AWS migration (future)

ECS/EKS, RDS, ALB, Secrets Manager, AMP/CloudWatch — keep API contracts; replace local docker scale with cloud autoscaling. Still requires a full compliance program before real PHI.

## License / disclaimer

Portfolio demonstration only. No warranty. Do not store real patient data.
