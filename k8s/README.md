# Kubernetes (kind / Minikube)

Local orchestration for CarePulse. Prefer **Docker Compose** for day-to-day demos; use this folder to show HPA scaling and recovery.

## kind quick start

```bash
kind create cluster --name carepulse
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/secrets.example.yaml
# Build and load the API image
docker build -t carepulse-api:local ./backend
kind load docker-image carepulse-api:local --name carepulse
kubectl apply -f k8s/postgres.yaml
kubectl apply -f k8s/api.yaml
kubectl apply -f k8s/ingress-nginx.yaml
kubectl -n carepulse get pods,hpa,svc
```

Metrics Server is required for HPA:

```bash
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
# On kind, patch metrics-server with --kubelet-insecure-tls if needed
```

Persistent volume claims demonstrate durable PostgreSQL storage across pod restarts. HPA targets 65% CPU with min 1 / max 4 replicas.
