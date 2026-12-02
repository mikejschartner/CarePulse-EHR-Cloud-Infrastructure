# Troubleshooting & recovery

| Problem | Fix |
|---|---|
| Docker API pipe / daemon errors | Start Docker Desktop; wait until it is healthy |
| `controller` exits with `No module named app` | Ensure controller `working_dir` is `/app` and `PYTHONPATH=/app` |
| Port 8080 in use | Stop the other process or change nginx ports in `docker-compose.yml` |
| Login always fails | Check `docker compose logs api`; confirm seed ran; password `CarePulseDemo2026!` |
| Lab buttons 404 | Controller must be healthy; nginx routes lab paths to controller |
| Scale fails | Controller needs `/var/run/docker.sock`; Docker Desktop Linux engine running |
| Lost data after `down -v` | Volume wipe is destructive; use `docker compose stop` or launcher shutdown to keep `carepulse_pg` |
| Autoscaler not moving | Auto mode on; CPU target; cooldown; generate enough load; watch controller logs |
| Clear injected fault | Admin → Fault “None”, or `POST /api/recovery` |
| Rebuild exe | `powershell -ExecutionPolicy Bypass -File scripts\build_launcher.ps1` |

Recovery demo: apply a fault during a short test, then Recovery / clear fault, confirm service health returns and a recovery event is stored on the test report.
