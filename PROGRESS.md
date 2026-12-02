# CarePulse EHR — Progress Tracker

## Status
- **Stage:** Finalized & published (2026-12-02)
- Flagship portfolio project with live demo + measured HPA results

## Done this finalize pass
- [x] Push-trigger investigation (3 attempts) — documented in `docs/CICD.md`; retain `workflow_dispatch`
- [x] Rollback verified (`scripts/verify_rollback.ps1` → `ROLLBACK_OK`)
- [x] Isolated Terraform sandbox apply (`terraform/sandbox`, live `.env` preserved)
- [x] App smoke: health + doctor patients after rollback
- [x] Demo video captions: +260.9% throughput, −56.7% p95, 1→4→1, controlled CPU benchmark
- [x] README / PERFORMANCE / ARCHITECTURE / CICD / Terraform README updated
- [x] Portfolio: video, HPA chart, copy refresh

## Manual / external
- [ ] AWS portfolio hosting (user)
- [ ] GitHub profile pin (optional)
- [ ] Push→Actions intermittent: probe `8fd2704` got 0 suites; later push/dispatch runs enqueue again — keep `workflow_dispatch` as backup (see `docs/CICD.md`)

## Key links
- https://github.com/mikejschartner/CarePulse-EHR-Cloud-Infrastructure
- https://mikejschartner.github.io/Mike-Schartner-Portfolio/
- HPA raw: `docs/benchmarks/hpa_on_vs_off.json`
