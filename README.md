# Metrics, Logs & Traces: Build Your Own Observability Stack

**CloudAdhar × Grafana & Friends Mumbai – Hands-on Workshop**

Deploy an app with Docker Compose and observe it with a fully self-hosted stack:
**Prometheus** (metrics) · **Loki** (logs) · **Tempo** (traces) · **Grafana** (dashboards).

```
                 ┌──────────────── metrics (/metrics) ──────────────┐
                 │                                                  ▼
  loadgen ──▶  CloudAdhar Shop app ── traces (OTLP) ──▶ Tempo ──▶ Prometheus
                 │                                     (service graph)  │
                 └── logs (stdout) ──▶ Alloy ──▶ Loki                   │
                                                  │                     │
                                                  ▼                     ▼
                                     ┌──────────────── Grafana ────────────────┐
                                     │  dashboards · log ⇄ trace correlation   │
                                     └─────────────────────────────────────────┘
```

## Prerequisites

- Docker Desktop (Windows/Mac) or Docker Engine + Compose v2 (Linux)
- ~4 GB free RAM
- Free ports: 3000, 3100, 3200, 4317, 4318, 5001, 9090, 9115, 12345

## Run it

```bash
git clone https://github.com/cloudadhar/grafana-workshop.git
cd grafana-workshop
docker compose up -d --build
docker compose ps        # all services should be "running"
```

Wait about 1 minute for data to flow in, then open:

| What | URL | Login |
|---|---|---|
| **Grafana** | http://localhost:3000 | admin / admin (skip password change) |
| Prometheus | http://localhost:9090 | – |
| Blackbox Exporter (synthetic checks) | http://localhost:9115 | – |
| The app | http://localhost:5001 | – |
| Alloy UI | http://localhost:12345 | – |

In Grafana go to **Dashboards → Observability Workshop → CloudAdhar Shop – Metrics, Logs & Traces**.

## The app

`CloudAdhar Shop` is a tiny Flask API that produces all three signals:

| Endpoint | Behaviour |
|---|---|
| `/api/products` | fast, always works |
| `/api/checkout` | calls "inventory" and "payment"; ~15% of payments fail with a 500 |
| `/api/slow` | takes 0.8–2 s |
| `/metrics` | Prometheus metrics |

A `loadgen` container keeps sending traffic so the dashboard is never empty.

## What's in the box

```
grafana-workshop/
├── docker-compose.yml          # the whole stack
├── app/                        # Flask app (metrics + JSON logs + OpenTelemetry traces)
├── loadgen/loadgen.sh          # traffic generator
├── prometheus/prometheus.yml   # scrape config
├── loki/loki.yaml              # single-node Loki
├── alloy/config.alloy          # ships Docker container logs to Loki
├── tempo/tempo.yaml            # receives OTLP traces, generates service-graph metrics
├── grafana/provisioning/       # data sources + dashboard auto-loaded on start
├── grafana/dashboards/         # the starter dashboard
├── QUERIES.md                  # PromQL / LogQL / TraceQL cheat sheet
└── WORKSHOP-GUIDE.md           # speaker run-sheet
```

## Build your own dashboard

Follow **[LIVE-DASHBOARD.md](LIVE-DASHBOARD.md)** to build a live dashboard by hand, panel by panel, with every query and the official docs.

## Try these

1. **Explore → Prometheus:** `sum by (endpoint) (rate(http_requests_total[1m]))`
2. **Explore → Loki:** `{service="app"} | json | level="error"`. Expand a line and click **View trace**.
3. **Explore → Tempo:** `{ status = error }`. Open a trace and click **Logs for this span**.
4. **Explore → Tempo → Service Graph** tab: see how the app's spans connect.

Full query list: [QUERIES.md](QUERIES.md)

## Clean up

```bash
docker compose down -v
```

## Troubleshooting

| Problem | Fix |
|---|---|
| Port already in use | Stop the other app, or change the left side of the port in `docker-compose.yml` (e.g. `3001:3000`) |
| No logs in Loki (Windows/Mac) | Make sure Docker Desktop is running; Alloy reads `/var/run/docker.sock` |
| Dashboard empty | Wait 1–2 min; check `docker compose logs app loadgen` |
| Tempo panel says "no data" | Set the time range to *Last 15 minutes* and refresh |
| Image pull fails for a tag | Change that image to `:latest` in `docker-compose.yml` |

---
Made by **Gangadhar Ure** · [CloudAdhar](https://youtube.com/@cloudadhar) · [LinkedIn](https://linkedin.com/in/gangadharure)
