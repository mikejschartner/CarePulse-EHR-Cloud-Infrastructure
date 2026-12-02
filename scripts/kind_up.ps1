# Create kind cluster, load image, apply CarePulse k8s manifests + metrics-server
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$env:Path = "$env:USERPROFILE\bin;C:\Program Files\Docker\Docker\resources\bin;$env:Path"
Set-Location $Root

kind version
$clusters = @(kind get clusters 2>$null)
if ($clusters -notcontains 'carepulse') {
  kind create cluster --config k8s/kind-config.yaml
} else {
  Write-Host "kind cluster carepulse already exists"
}

Write-Host "Building API image..."
docker build -t carepulse-api:local ./backend
kind load docker-image carepulse-api:local --name carepulse

kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/secrets.example.yaml
kubectl apply -f k8s/postgres.yaml
kubectl apply -f k8s/api.yaml
kubectl apply -f k8s/ingress-nginx.yaml

# metrics-server for HPA
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl -n kube-system patch deployment metrics-server --type=json -p="[{`"op`":`"add`",`"path`":`"/spec/template/spec/containers/0/args/-`",`"value`":`"--kubelet-insecure-tls`"}]"

Write-Host "Waiting for API rollout..."
kubectl -n carepulse rollout status deployment/api --timeout=180s
kubectl -n carepulse get deploy,hpa,svc,pods
Write-Host "NodePort web: http://127.0.0.1:8088 (if web service uses 30080)"
