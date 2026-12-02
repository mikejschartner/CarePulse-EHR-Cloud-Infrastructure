# CarePulse — short demonstration guide (recording script)

**Disclaimer on camera:** fictional data, local portfolio lab, not HIPAA, not clinical use.

1. **Start** — Double-click `CarePulse.exe` (or `docker compose up -d --build`). Show health success and browser open on `http://localhost:8080`.
2. **Patient message** — Sign in as Lucas (`lucas.bennett@example.test` / `CarePulseDemo2026!`). Send a message to the doctor. Sign out.
3. **Doctor inbox** — Sign in as Dr. Carter. Open Messages; show Lucas’s message; reply. Sign out; re-enter as Lucas to show the reply.
4. **Clinical write** — As doctor, add a visit note for Lucas; sign in as patient and show it under My Records.
5. **Bad login** — Enter a wrong password five times; show temporary lockout.
6. **Admin lab** — Sign in as `admin@example.test`. Open Cloud Operations. Start a 30s mixed workload at ~25–50 rps. Show live requests, avg/p95/p99, CPU, replicas.
7. **Autoscaling compare** — Run the same workload with Auto on, then Lab Settings → Manual (min=max=1) and repeat. Open Test History; export JSON; call out latency/error differences and real bottlenecks (CPU saturation, single-replica queueing, DB under fault).
8. **Fault + recovery** — Select Database slowdown or API delay during a short test; clear fault / use recovery; show service health flip and logs.
9. **Persistence** — Restart via launcher; sign back in; show messages and test history still present.
10. **Close** — Clean shutdown; state volumes retained.

Keep the recording under ~8–10 minutes. Point at Prometheus (`:9090`) only if time allows.
