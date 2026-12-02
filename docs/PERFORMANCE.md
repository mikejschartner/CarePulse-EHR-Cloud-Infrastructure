# Performance testing methodology & actual results

## Method

- Generator: controller issues real HTTP requests through Nginx.
- Samples each second: RPS, errors, avg / running p95 / p99, docker stats CPU/memory, replica count.
- Persisted in PostgreSQL `performance_tests`.
- Caps: ≤100 rps, ≤120s, ≤4 replicas.

## Autoscaling (CPU target)

Identical ~40 rps / 45s mixed workload:

| Mode | Requests | Errors | Avg ms | p95 ms | p99 ms | Peak replicas | Scale events |
|---|---:|---:|---:|---:|---:|---:|---|
| Auto OFF (max=1) | 1800 | 0 | 54.4 | 94.1 | 109.7 | 1 | none |
| Auto ON (target 40%) | 1760 (stopped near end) | 0 | 58.9 | — | — | 1 | **none** |

**Finding:** docker stats CPU stayed ~0–2% on this light authenticated GET mix, so the CPU threshold never tripped. That is a real measurement, not a missing feature — CPU-based HPA needs CPU-bound work or a lower/different signal. Manual scale and Nginx LB remain verified separately.

## Capacity / load balancing (manual replicas)

Identical **50 rps / 40s** workload:

| Replicas | Requests | Errors | Avg ms | p95 ms | p99 ms |
|---:|---:|---:|---:|---:|---:|
| 1 | 2000 | 0 | **75.8** | 108.9 | 120.8 |
| 2 (least_conn) | 2000 | 0 | **65.0** | 111.0 | 121.9 |

**Finding:** Adding a second API replica cut average latency by ~14% (75.8 → 65.0 ms) with zero errors. p95/p99 stayed similar — tail latency on this laptop is dominated by Docker Desktop networking and per-request auth/DB work, not only single-replica queueing. Bottlenecks identified: (1) Docker Desktop overhead on Windows, (2) light CPU so autoscaler idle, (3) tail latency not fully healed by scale-out alone.

Raw JSON: `docs/benchmarks/capacity_comparison.json`, `docs/benchmarks/autoscale_comparison.json`.

## Troubleshoot

| Symptom | Action |
|---|---|
| Autoscaler idle | Check CPU samples; raise load or lower target; use manual scale for demos |
| Scale fails | Controller docker.sock + compose file mount |
| Health down | `docker compose logs api db controller` |
