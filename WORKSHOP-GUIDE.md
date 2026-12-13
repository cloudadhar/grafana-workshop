# Speaker Guide – Metrics, Logs & Traces Workshop

**Grafana & Friends Mumbai · Online · 13 Dec 2026, 7:00 PM**
Planned for **~90 min**. If you have 60 min, shorten Part 5 and skip the bonus.

---

## ✅ Before you go live (do this by 6:15 PM)

- [ ] `docker compose up -d --build` on your laptop, **at least 30 min before**, so all images are already downloaded
- [ ] `docker compose ps`: all 7 services running
- [ ] Grafana opens at localhost:3000 and the dashboard shows data
- [ ] Repo pushed to GitHub, link ready to paste in chat
- [ ] Browser zoom at 125–150% so attendees can read; close other tabs
- [ ] Turn off notifications; charger plugged in
- [ ] Keep `QUERIES.md` open in a second tab

**Backup plan:** if live setup breaks, keep your own already-running stack to show. Never debug for more than 2 minutes live; say "let's move on, I'll share the fix after the session".

---

## Agenda at a glance

| Time | Part | What happens |
|---|---|---|
| 0:00–0:08 | 1. Intro | You, the agenda, why observability |
| 0:08–0:20 | 2. Concepts | Metrics vs logs vs traces, the stack |
| 0:20–0:35 | 3. Deploy | Walk the compose file, `docker compose up` |
| 0:35–0:55 | 4. Metrics + PromQL | Prometheus, build panels |
| 0:55–1:10 | 5. Logs + LogQL | Loki, Alloy, log queries |
| 1:10–1:22 | 6. Traces + TraceQL | Tempo, debugging flow |
| 1:22–1:30 | 7. Wrap-up + Q&A | Recap, hackathon push, links |

---

## Part 1 – Intro (8 min)

**Say:**
- Quick intro: Gangadhar, Cloud & DevSecOps Lead, founder of CloudAdhar, 12+ years in cloud. Started in Linux support in 2014.
- "Today we won't use any paid tools or Grafana Cloud. Everything runs on your laptop with one Docker Compose file."
- "By the end you'll have a working stack and you'll know how to write queries for metrics, logs and traces."
- Ask the chat: *"Has anyone been woken up at 2 AM because production was down? Type yes in chat."* (engagement)

**Why observability (the hook):**
- Monitoring tells you *that* something is broken. Observability lets you ask *why*, even for problems you never predicted.
- Story: a checkout is failing for some users. Without observability you SSH into servers and grep logs. With it, you find the broken span in 2 minutes.

---

## Part 2 – Concepts (12 min)

**The three pillars – use the hospital analogy:**

| Signal | Hospital analogy | Answers | Tool |
|---|---|---|---|
| **Metrics** | Heart rate, BP monitor | *Is something wrong?* | Prometheus |
| **Logs** | Doctor's notes | *What happened?* | Loki |
| **Traces** | The patient's full journey through departments | *Where did it go wrong?* | Tempo |
| **Dashboards** | The hospital control room | *See it all together* | Grafana |

**Key points:**
- **Metrics** are numbers over time. Cheap to store, great for alerts and trends. Prometheus *pulls* (scrapes) them every few seconds.
- **Logs** are text events. Loki indexes only labels, not the full text, which makes it cheap. Alloy is the agent that ships logs.
- **Traces** follow one request across services. A trace is made of **spans**, each span is one step (DB call, payment call). Apps send them using **OpenTelemetry**.
- The magic is **correlation**: our logs carry a `trace_id`, so you can jump from a log line to its trace.

**Show the architecture diagram from README.md.**

---

## Part 3 – Deploy (15 min)

**Share the repo link in chat.** Ask attendees to clone it and follow along.

Walk through `docker-compose.yml` service by service. Spend ~1 min on each:

1. **app** – our Flask API. Point out `OTEL_EXPORTER_OTLP_ENDPOINT` – "this is where traces go".
2. **loadgen** – fake users so we have data.
3. **prometheus** – mention `--web.enable-remote-write-receiver`: Tempo will write service-graph metrics into it.
4. **loki + alloy** – Alloy mounts the Docker socket and reads container logs. Show `alloy/config.alloy`: discover → relabel → read → send. "Four blocks, that's the whole log pipeline."
5. **tempo** – ports 4317 (gRPC) and 4318 (HTTP) are OTLP, the OpenTelemetry protocol.
6. **grafana** – data sources and dashboards are *provisioned*, no clicking needed.

Open `app/app.py` briefly and show the three signals in code:
- `Counter` / `Histogram` → metrics
- `JsonFormatter` adds `trace_id` → logs
- `tracer.start_as_current_span("payment.charge")` → traces

**Run:**
```bash
docker compose up -d --build
docker compose ps
```
While it starts (1–2 min), take questions or explain pull vs push.

Open http://localhost:5001/metrics: "this raw text is what Prometheus reads".

---

## Part 4 – Metrics & PromQL (20 min)

**In Prometheus UI (localhost:9090):**
- Status → Targets: show all targets UP
- Type `http_requests_total` → "a counter, it only goes up. Not useful alone."

**In Grafana → Explore → Prometheus, build step by step** (each line in QUERIES.md):
1. `http_requests_total` – raw
2. `rate(http_requests_total[1m])` – "per-second speed, like a car's speedometer instead of the odometer"
3. `sum by (endpoint) (rate(http_requests_total[1m]))` – group
4. Error rate % – "the most important number for your on-call"
5. p95 latency with `histogram_quantile` – explain: "95% of users get a response faster than this"

**Build a panel live:**
- Dashboards → New → Add visualization → Prometheus
- Paste the error-rate query, set unit to Percent (0–1), add thresholds green/orange/red
- Save. "That's how every dashboard is made – query + visualization + unit."

**Then open the ready-made dashboard** and walk through the four top stats: **RED method** = Rate, Errors, Duration.

---

## Part 5 – Logs & LogQL (15 min)

**Grafana → Explore → Loki:**
1. `{service="app"}` – "curly braces pick the stream, like choosing a WhatsApp group"
2. `{service="app"} |= "payment"` – text filter
3. `{service="app"} | json | level="error"` – parse JSON, filter by field. "Structured logs are a superpower."
4. `{service="app"} | json | duration_ms > 500` – slow requests from logs
5. `sum(rate({service="app"} | json | level="error" [1m]))` – turn logs into a graph

**Correlation moment (the wow part):**
- Expand an error log line → click **View trace** → the trace opens next to it.
- "From one log line to the full request journey in one click."

---

## Part 6 – Traces & TraceQL (12 min)

**Grafana → Explore → Tempo → TraceQL:**
1. `{ status = error }` – open one failed trace
2. Walk the waterfall: `GET /api/checkout` → `inventory.check` → `payment.charge` (red)
3. Click the span → see attributes (`payment.amount`, `http.route`)
4. Click **Logs for this span** → back to Loki
5. `{ duration > 500ms }` → slow `/api/slow` traces
6. `{ name = "payment.charge" && duration > 200ms }`

**Service Graph tab** – the map Tempo generated from traces into Prometheus.

**Tell the debugging story end-to-end (this is your key takeaway slide):**
> Dashboard shows error rate at ~15% → Loki says "payment failed: gateway timeout" → Tempo shows the `payment.charge` span failing. **Metrics → Logs → Traces.** Root cause in under 2 minutes.

---

## Part 7 – Wrap-up (8 min)

**Recap in 3 lines:**
1. Metrics say *something is wrong*, logs say *what*, traces say *where*.
2. The whole stack is open source and runs from one compose file.
3. Correlation (trace_id in logs) is what turns three tools into one story.

**Next steps for attendees:**
- Add an alert in Grafana on error rate > 10%
- Instrument their own app with OpenTelemetry
- Push the stack to a cloud VM or Kubernetes (Helm charts exist for all of it)

**Hackathon push:** "The Observability Hackathon is on **19 December at A. P. Shah Institute of Technology, Thane**, with ₹1,25,000 worth of rewards. Use this repo as your starter. Tag your teammates!"

**Share:** repo link, your LinkedIn and YouTube (@cloudadhar).

**Q&A** – likely questions are below.

---

## Likely questions & short answers

| Question | Answer |
|---|---|
| Prometheus vs Grafana? | Prometheus stores metrics; Grafana only visualizes. Grafana has no data of its own. |
| Why Loki and not ELK? | Loki indexes labels only, so it's much cheaper and simpler. ELK indexes full text, so search is more powerful but heavier. |
| Push or pull? | Prometheus pulls metrics. Logs and traces are pushed (Alloy → Loki, app → Tempo). |
| What is OpenTelemetry? | A vendor-neutral CNCF standard and SDK for producing traces, metrics and logs. Instrument once, send anywhere. |
| What is Alloy? | Grafana's telemetry collector (the successor to Promtail and Grafana Agent). It can collect logs, metrics and traces. |
| Will this work in production? | The idea, yes. For production, add persistent volumes, object storage (S3) for Loki/Tempo, HA, authentication and retention policies. |
| Mimir? | Mimir is a horizontally scalable long-term store for Prometheus metrics. Use it when one Prometheus isn't enough. |
| What is p95 / p99? | 95% (or 99%) of requests were faster than this value. Averages hide slow users; percentiles don't. |
| How much data is retained here? | Short-term only. It's for learning; `docker compose down -v` removes all of it. |
| Kubernetes? | Same tools. Use the kube-prometheus-stack and Loki/Tempo Helm charts, and Alloy as a DaemonSet. |

---

## Bonus (if time allows)

**Create an alert:** Alerting → Alert rules → New → query
`sum(rate(http_requests_total{status=~"5.."}[1m])) / sum(rate(http_requests_total[1m]))`
→ condition `IS ABOVE 0.1` → evaluate every 1m. Show it firing.

**Break it on purpose:** `docker compose stop tempo` → traces stop and the app logs export errors → `docker compose start tempo`. "This is why we monitor the monitoring stack too."
