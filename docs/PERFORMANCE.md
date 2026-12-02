# Performance testing methodology & actual results

## Method

- Generator: controller issues real HTTP requests through Nginx (Compose) or in-cluster load pods (kind).
- Samples: RPS, errors, avg / p95 / p99, CPU/memory, replica count, scale events.
- Persisted in PostgreSQL `performance_tests` for Compose lab runs.
- Caps: ≤100 rps, ≤120s, ≤4 replicas.

## Kubernetes HPA (kind) — primary autoscaling proof

Cluster: `kind` / namespace `carepulse` · HPA target **40% CPU** · min 1 · max 4 · API requests `100m` CPU.

Sequence verified:

1. Start at **1** ready API replica  
2. Sustained `/api/load/cpu` traffic  
3. HPA desired replicas rose **1 → 2 → 3 → 4** with measured CPU ≫ 40%  
4. New pods became Ready and received traffic  
5. Traffic stopped → automatic scale-down to **1**

### Identical workload: HPA off vs on (in-cluster, avoids port-forward bottleneck)

| Mode | Peak replicas | Throughput | Avg latency | p95 |
|---|---:|---:|---:|---:|
| HPA OFF (`maxReplicas=1`) | 1 | **20.24 rps** | 1181.6 ms | 1401.1 ms |
| HPA ON (1–4 @ 40%) | 4 | **73.05 rps** | 327.6 ms | 607.2 ms |

**+260.9% throughput** with HPA enabled; p95 **1401 → 607 ms (−56.7%)**. Label these as a **controlled CPU-intensive benchmark**, not typical interactive EHR traffic.

**Bottleneck note:** `/api/load/cpu` intentionally burns CPU (~60–80 ms/request). Per-request latency has a compute floor near burn time. HPA’s clear win here is **aggregate capacity under concurrency** (less queueing), not magic reduction of the burn itself. Port-forward load tests understated gains; in-cluster Service traffic is the honest path.

Raw: `docs/benchmarks/hpa_on_vs_off.json`, `docs/benchmarks/hpa_autoscaling_results.json`.

## Compose lab autoscaler (CPU stress workload)

Docker Desktop reports CPU% of the **whole host**. The controller now normalizes to a one-core scale so targets like 35–65% are meaningful. With **CPU stress autoscaling** workload, Compose auto mode produced real scale events (1↔2) saved in test history.

Raw: `docs/benchmarks/compose_auto_on_vs_off.json`.

## Capacity / load balancing (manual replicas, light GET mix)

Identical **50 rps / 40s** mixed clinical workload:

| Replicas | Requests | Errors | Avg ms | p95 ms | p99 ms |
|---:|---:|---:|---:|---:|---:|
| 1 | 2000 | 0 | **75.8** | 108.9 | 120.8 |
| 2 (least_conn) | 2000 | 0 | **65.0** | 111.0 | 121.9 |

~**14%** average latency improvement from Nginx load balancing alone.

## Reliability (verified)

- Unauthorized `/api/patients` → **401**  
- Patient cannot read `/api/lab/settings` → **403**  
- Fault inject → recovery clears fault  
- Clinical record persisted across `docker compose restart api`  

Raw: `docs/benchmarks/reliability_results.json`.

## Troubleshoot

| Symptom | Action |
|---|---|
| Autoscaler idle on light GETs | Use **CPU stress autoscaling** workload or kind HPA |
| Compose CPU looks tiny | Host-relative docker stats; controller normalizes × `os.cpu_count()` |
| Scale fails | Controller docker.sock + compose file mount |
| HPA cpu unknown | Wait for metrics-server; kind needs `--kubelet-insecure-tls` |
