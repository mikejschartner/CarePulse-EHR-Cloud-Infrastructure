# CarePulse EHR — Progress Tracker

## Status overview
- **Current stage:** E2E verified · real kind HPA · live demo video · docs updated
- **Last updated:** 2026-12-02

## Completed
- [x] Full local stack (FastAPI, Postgres, Compose, Nginx, Prometheus, controller lab)
- [x] Frontend wired; UI preserved
- [x] Real Kubernetes HPA on kind (scale 1→4→1) with metrics-server
- [x] HPA on vs off measured (+260.9% throughput in-cluster)
- [x] Compose CPU normalization + CPU stress workload (real scale events)
- [x] Reliability: fault/recovery, 401/403, DB persist across API restart
- [x] Browser E2E (3 roles, messaging, admin diagnostics)
- [x] Live demo MP4 (Playwright UI + kubectl HPA frames) in `docs/demo/`
- [x] GitHub repo + self-hosted CI path
- [x] Portfolio flagship project (prior); refresh after this push

## Verified
- kind HPA: `docs/benchmarks/hpa_on_vs_off.json`, `hpa_autoscaling_results.json`
- Compose auto history + `compose_auto_on_vs_off.json`
- Reliability: `docs/benchmarks/reliability_results.json`
- Scripts: `scripts/kind_up.ps1`, `hpa_demo.py`, `hpa_compare_incluster.py`, `assemble_demo_video.py`, `e2e_workflows.py`

## Incomplete / manual follow-ups
- [ ] Profile pin (GitHub UI) — optional
- [ ] AWS portfolio hosting update (user will do manually)
- [ ] GitHub **push** triggers for Actions briefly failed to enqueue (manual `workflow_dispatch` used for run 46945425093) — re-check push triggers if it recurs
- [ ] Terraform `apply` optional — `terraform plan` OK; Compose already running (apply would rewrite `.env`)
- [ ] Demo video is 5:03 (meets 5–8 min floor); chapter cards pad HPA terminal evidence around live Playwright UI capture

## Decisions / issues fixed
- Light GETs never tripped CPU autoscaler — added `/api/load/cpu` + workload option
- Docker Desktop CPU% is host-wide — normalize × `os.cpu_count()` for Compose targets
- Port-forward bottleneck hid HPA gains — compare uses in-cluster load pods
- kind metrics-server needs `--kubelet-insecure-tls`
- Demo video replaced montage with live Playwright + real HPA frames
