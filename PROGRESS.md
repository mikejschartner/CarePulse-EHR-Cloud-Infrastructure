# CarePulse EHR — Progress Tracker

## Status overview
- **Current stage:** Complete for local portfolio scope (HPA + live demo + repos)
- **Last updated:** 2026-12-02

## Completed
- [x] Full local stack (FastAPI, Postgres, Compose, Nginx, Prometheus, controller lab)
- [x] Frontend wired; UI preserved
- [x] Real Kubernetes HPA on kind (scale 1→4→1) with metrics-server
- [x] HPA on vs off measured (+260.9% throughput in-cluster)
- [x] Compose CPU normalization + CPU stress workload (real scale events)
- [x] Reliability: fault/recovery, 401/403, DB persist across API restart
- [x] Browser E2E (3 roles, messaging, admin diagnostics)
- [x] Live demo MP4 ~5:03 (Playwright UI + kubectl HPA frames) in `docs/demo/`
- [x] GitHub + portfolio updated with new video and HPA numbers
- [x] CI test + self-hosted deploy verified (run `46946209800`); UI title deployed to `Cloud Lab Demo`

## Verified artifacts
- `docs/benchmarks/hpa_on_vs_off.json`, `hpa_autoscaling_results.json`
- `docs/benchmarks/compose_auto_on_vs_off.json`, `reliability_results.json`
- Demo: https://github.com/mikejschartner/CarePulse-EHR-Cloud-Infrastructure/blob/main/docs/demo/carepulse-demo.mp4
- Portfolio: https://mikejschartner.github.io/Mike-Schartner-Portfolio/ (embedded video 200 OK)

## Incomplete / manual follow-ups
- [ ] Profile pin (GitHub UI) — optional
- [ ] AWS portfolio hosting update (user will do manually)
- [ ] Push-triggered Actions runs did not enqueue for several commits; `workflow_dispatch` works and deploy succeeded — investigate GitHub push trigger if needed
- [ ] Terraform `apply` optional — `plan` OK; Compose already up (apply would rewrite `.env`)
- [ ] Rollback path not re-exercised this session (deploy health passed so rollback skipped)

## Decisions / issues fixed
- Light GETs never tripped CPU autoscaler — added `/api/load/cpu` + workload option
- Docker Desktop CPU% is host-wide — normalize × `os.cpu_count()` for Compose targets
- Port-forward bottleneck hid HPA gains — compare uses in-cluster load pods
- kind metrics-server needs `--kubelet-insecure-tls`
