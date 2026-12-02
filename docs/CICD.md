# CI/CD, self-hosted runner, rollback

## Pipeline

1. **Pull requests / pushes:** `validate` on `ubuntu-latest` — pytest, `docker compose config`, image build. PRs **do not** use the self-hosted runner.
2. **Push to `main` only:** after validate succeeds, `deploy` on `[self-hosted, carepulse-local, Windows]`.
3. Deploy runs `docker compose up -d --build` **without** `-v` (DB history preserved).
4. Health poll `http://127.0.0.1:8080/api/health`.
5. On failure: rollback step re-runs compose up and re-checks health; appends `docs/DEPLOYMENT_HISTORY.md`.

## Register the runner (one-time, $0)

1. Repo → Settings → Actions → Runners → New self-hosted runner → Windows.
2. Or use the script: `scripts/setup_self_hosted_runner.ps1` (prompts for a registration token from the GitHub UI).
3. Labels required: `self-hosted`, `carepulse-local`, `Windows`.
4. Keep the machine awake and the runner service running for deploys.
5. Optional GitHub Environment `local-lab` with required reviewers for extra protection.

## Security

- Untrusted PR code never executes on your PC via this workflow’s deploy job (`if: push && main`).
- Secrets stay in `.env` on the runner host (not in git).
- Docker socket remains local to the lab host.

## Troubleshoot

| Issue | Action |
|---|---|
| Deploy queued forever | Start runner; check labels |
| Health fail | `docker compose logs api controller db` |
| Rollback | Redeploy last good commit or `git checkout <sha>` + compose up |
| Tests blocked deploy | Fix pytest on the validate job first |
