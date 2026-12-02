# Kubernetes (kind) — Horizontal Pod Autoscaling

Day-to-day EHR UI runs on **Docker Compose** (`http://localhost:8080`). This folder provisions a **kind** cluster that proves real Kubernetes HPA.

## Verified on this host

- Cluster: `kind` name `carepulse`
- HPA `api-hpa`: CPU **40%** of request (`100m`), min **1**, max **4**
- metrics-server with `--kubelet-insecure-tls` (required on kind)
- Observed scale-up **1 → 4** under `/api/load/cpu` stress and scale-down back to **1**
- In-cluster on/off compare: **+260.9%** throughput with HPA enabled  
  See `docs/benchmarks/hpa_on_vs_off.json` and `docs/PERFORMANCE.md`

## Quick start

```powershell
powershell -ExecutionPolicy Bypass -File scripts\kind_up.ps1
# or step-by-step:
kind create cluster --config k8s/kind-config.yaml
docker build -t carepulse-api:local ./backend
kind load docker-image carepulse-api:local --name carepulse
kubectl apply -f k8s/namespace.yaml -f k8s/secrets.example.yaml -f k8s/postgres.yaml -f k8s/api.yaml
# metrics-server + insecure TLS patch (see scripts/kind_up.ps1)
```

Load / compare:

```powershell
python scripts\hpa_demo.py
python scripts\hpa_compare_incluster.py
```

## Notes

- Prefer in-cluster load generators for capacity tests; `kubectl port-forward` can bottleneck and hide HPA gains.
- Compose remains the operator UX (`CarePulse.exe`); kind is the HPA evidence path.
