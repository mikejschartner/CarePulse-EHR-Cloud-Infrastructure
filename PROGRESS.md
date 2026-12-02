# CarePulse EHR — Progress Tracker

## Status overview
- **Current stage:** Published + CI/CD verified
- **Last updated:** 2026-12-02

## Completed
- [x] Full local stack (FastAPI, Postgres, Compose, Nginx, Prometheus, controller lab)
- [x] Frontend wired; UI preserved
- [x] Measured capacity benchmarks (1 vs 2 replicas) + honest autoscaler CPU finding
- [x] Demo MP4 + thumbnail (`docs/demo/`)
- [x] Learning / interview / CICD / performance docs
- [x] GitHub repo: https://github.com/mikejschartner/CarePulse-EHR-Cloud-Infrastructure
- [x] Self-hosted runner `carepulse-local` online
- [x] CI validate + deploy-local succeeded (run 46934104546)
- [x] Portfolio updated: CarePulse lead project + embedded video
  - https://github.com/mikejschartner/Mike-Schartner-Portfolio

## Verified
- Pytest on GitHub-hosted runner; deploy on self-hosted Windows runner
- Post-deploy `/api/health` OK; UI served
- Messaging, RBAC, scale, load tests (prior session + benchmarks)

## Incomplete / manual follow-ups
- [ ] Profile pin (API pin mutation unavailable with current token scopes) — pin CarePulse in GitHub profile UI if desired
- [ ] kind/Minikube live HPA exercise (manifests present; tools not installed here)
- [ ] Terraform binary not installed locally — config ready
- [ ] Demo video is captioned screenshot montage (~70s), not a live desktop capture of CarePulse.exe click-through
- [ ] AWS portfolio site update (user will do manually)

## Decisions / issues fixed
- Unquoted `sqlite+pysqlite:///:memory:` broke Actions YAML parsing
- CI needed `PYTHONPATH=.`
- Docker `{{.Id}}` in workflows is unsafe (Actions expression parser)
- CPU autoscaler idle on light GETs — documented honestly; capacity compare used manual replicas
