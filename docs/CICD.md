# CI/CD

## Pipeline

- **Validate** (GitHub-hosted `ubuntu-latest`): pytest + Docker image build  
- **Deploy** (self-hosted `carepulse-local` Windows runner): `docker compose up -d --build` **without** `-v` (preserves Postgres volume)  
- Health gate on `http://127.0.0.1:8080/api/health`  
- On deploy failure: **Rollback** job re-runs `docker compose up -d` and re-checks health  

Workflow: `.github/workflows/ci.yml` (supports `push`, `pull_request`, `workflow_dispatch`).

## Push trigger investigation (2026-12-02)

| Attempt | Action | Result |
|---|---|---|
| 1 | Correlate recent `main` commits vs Actions runs | Push-triggered runs stopped after `6e59034` (~17:41Z); later pushes created **0** check suites |
| 2 | Probe commit `8fd2704` (`docs/benchmarks/push_trigger_probe.txt`) | Push succeeded to `main`; **0** Actions runs / check suites for that SHA |
| 3 | API: workflow `CI` is `active`; repo Actions enabled; default branch `main` | No suites attached to probe SHA — push events are not enqueueing workflows |

**Status:** Intermittent GitHub delivery — several afternoon pushes (including probe `8fd2704`) created **0** check suites despite an active workflow; later the same day push runs resumed (`46947993007`, `46948135500`). Not a YAML parse failure (`workflow_dispatch` always worked).

**Mitigation retained:** if a push creates no run within a few minutes:

```bash
gh workflow run CI --repo mikejschartner/CarePulse-EHR-Cloud-Infrastructure --ref main
```

Also:

```bash
gh workflow run CI --repo mikejschartner/CarePulse-EHR-Cloud-Infrastructure --ref main
```

Verified successful test + self-hosted deploy: run `46946209800` (and later dispatch runs).

## Rollback verification

Local procedure (does not wipe volumes):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verify_rollback.ps1
```

Simulates a bad deploy by stopping API containers, then applies the same compose-up recovery used in CI.

## Self-hosted runner

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_self_hosted_runner.ps1
```

Labels: `self-hosted`, `carepulse-local`, `Windows`.
