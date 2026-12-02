# Interview prep — CarePulse talking points

**One-liner:** Local $0 cloud-engineering lab: FastAPI EHR UI wired to Postgres, Nginx LB, measured load tests, Compose autoscaling, Prometheus, CI/CD to a trusted self-hosted runner. Fictional data only — not HIPAA.

## Decisions to defend

1. **Why separate `controller` from `api`?** Scaling API replicas must not duplicate the load-test orchestrator or multiply docker.sock clients. Lab endpoints stay singleton; clinical API scales.
2. **Why not expose Docker to the browser?** Attack surface. Admin JWT → allowlisted backend actions only.
3. **Why Argon2 + JWT?** Modern password hashing; stateless API auth suitable for multiple replicas; lockout + audit on the server.
4. **Why Compose first, then K8s?** Prove the app and metrics locally cheaply; K8s manifests show HPA/orchestration path without forcing kind for daily demos.
5. **Why measure instead of simulate?** Portfolio credibility — bottlenecks (CPU, cooldown, single replica queueing) are only meaningful if numbers are real.

## Likely questions

- How do patients stay isolated? Token `patient_id` + `/api/me/*` and ownership checks; never trust client IDs for authz.
- What happens on deploy? Tests on GitHub-hosted runner → only main → self-hosted `compose up` → health → keep volumes; failure → rollback attempt.
- What bottleneck did you see? Cite `docs/PERFORMANCE.md` / `docs/benchmarks/autoscale_comparison.json` from your machine.

## Demo path (2 minutes)

Patient message → doctor reply → admin 30–45s test → show replicas/p95 → Test History compare auto on/off → mention CI deploy.
