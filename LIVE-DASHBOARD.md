# Build a Live Grafana Dashboard by Hand

The repo already ships a ready-made dashboard. This guide is for building your **own** dashboard from zero, panel by panel, so you learn how every piece works.

Time needed: about 25 minutes.

---

## 0. Before you start

1. The stack is running:
   ```bash
   docker compose up -d
   docker compose ps        # every service should be "running"
   ```
2. Open Grafana at **http://localhost:3000** and log in with `admin` / `admin` (skip the password change).
3. Check the data sources: **Connections → Data sources**. You should see **Prometheus**, **Loki** and **Tempo**. They are already set up for you.

> Tip: if a panel says "No data", set the time range (top right) to **Last 15 minutes** and wait a minute for the load generator to send traffic.

---

## 1. Create an empty dashboard

1. Left menu → **Dashboards** → **New** → **New dashboard**.
2. Click **+ Add visualization**.
3. Pick the **Prometheus** data source.
4. You are now in the panel editor:
   - **Query** at the bottom (where you type PromQL, LogQL or TraceQL)
   - **Visualization** type on the top right (Time series, Stat, Logs, Table...)
   - **Panel options** on the right (title, units, thresholds)
5. Switch the query editor from **Builder** to **Code** so you can paste the queries below.

To add each next panel: **Add → Visualization** at the top of the dashboard.

Save often: **Save dashboard** (top right) → name it `My Shop Dashboard`.

---

## 2. Metrics panels (Prometheus)

### Panel 1: Requests per second
| Setting | Value |
|---|---|
| Visualization | **Stat** |
| Query | `sum(rate(http_requests_total[1m]))` |
| Title | `Requests / sec` |
| Standard options → Unit | `Throughput → requests/sec (rps)` |

### Panel 2: Error rate
| Setting | Value |
|---|---|
| Visualization | **Stat** |
| Query | `sum(rate(http_requests_total{status=~"5.."}[1m])) / sum(rate(http_requests_total[1m]))` |
| Title | `Error rate` |
| Unit | `Misc → Percent (0.0-1.0)` |
| Thresholds | Base = green, `0.05` = orange, `0.1` = red |
| Stat styles → Color mode | `Background solid` |

### Panel 3: p95 latency
| Setting | Value |
|---|---|
| Visualization | **Stat** |
| Query | `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))` |
| Title | `p95 latency` |
| Unit | `Time → seconds (s)` |
| Thresholds | Base = green, `0.5` = red |

### Panel 4: Traffic by endpoint
| Setting | Value |
|---|---|
| Visualization | **Time series** |
| Query | `sum by (endpoint) (rate(http_requests_total[1m]))` |
| Options → Legend | `{{endpoint}}` |
| Title | `Traffic by endpoint` |

### Panel 5: Errors by endpoint
| Setting | Value |
|---|---|
| Visualization | **Time series** |
| Query | `sum by (endpoint) (rate(http_requests_total{status=~"5.."}[1m]))` |
| Legend | `{{endpoint}}` |
| Title | `Errors by endpoint` |

### Panel 6: Orders, success vs failed
| Setting | Value |
|---|---|
| Visualization | **Bar gauge** |
| Query | `sum by (result) (increase(shop_orders_total[1h]))` |
| Legend | `{{result}}` |
| Title | `Orders in the last hour` |

**What you learned:** counters need `rate()` or `increase()`; `sum by (label)` splits a line per label; histograms need `histogram_quantile()`.

---

## 3. Log panels (Loki)

Change the data source of the new panel to **Loki**.

### Panel 7: Error logs
| Setting | Value |
|---|---|
| Visualization | **Logs** |
| Query | `{service="app"} \| json \| level="error"` |
| Title | `Payment errors` |

Click a log line: you will see a **trace_id** field with a **Tempo** button. That jumps straight to the trace.

### Panel 8: Log lines per level
| Setting | Value |
|---|---|
| Visualization | **Time series** |
| Query | `sum by (level) (count_over_time({service="app"} \| json [1m]))` |
| Legend | `{{level}}` |
| Title | `Logs per minute by level` |

**What you learned:** `{...}` picks the log stream, `| json` turns each line into fields, and `count_over_time` turns logs into a graph.

---

## 4. Trace panels (Tempo)

Change the data source to **Tempo** and choose the **TraceQL** query type.

### Panel 9: Failed traces
| Setting | Value |
|---|---|
| Visualization | **Table** |
| Query | `{ status = error }` |
| Title | `Failed requests (click a trace)` |

### Panel 10: Slow payments
| Setting | Value |
|---|---|
| Visualization | **Table** |
| Query | `{ name = "payment.charge" && duration > 200ms }` |
| Title | `Slow payments` |

### Panel 11: Service graph
| Setting | Value |
|---|---|
| Data source | **Tempo** |
| Query type | **Service Graph** |
| Visualization | **Node Graph** |
| Title | `Who calls whom` |

**What you learned:** a trace is one request; each step is a span; TraceQL filters on span name, duration and status.

---

## 5. Synthetic monitoring panels (Blackbox Exporter)

Back to the **Prometheus** data source.

### Panel 12: Are the checks passing?
| Setting | Value |
|---|---|
| Visualization | **Stat** |
| Query | `probe_success{job=~"synthetic.*"}` |
| Legend | `{{instance}}` |
| Value mappings | `1` → `UP` (green), `0` → `DOWN` (red) |
| Title | `Synthetic checks` |

### Panel 13: Checkout success over 5 minutes
| Setting | Value |
|---|---|
| Visualization | **Time series** |
| Query | `avg_over_time(probe_success{job="synthetic-checkout"}[5m])` |
| Unit | `Percent (0.0-1.0)` |
| Title | `Checkout check success` |

**What you learned:** a probe hits the app from the outside like a real user, so you see what customers see.

---

## 6. Make it interactive: a variable

1. Dashboard **Settings → Variables → Add variable**.
2. Type: **Query**, Name: `endpoint`, Data source: **Prometheus**.
3. Query: `label_values(http_requests_total, endpoint)`.
4. Turn on **Multi-value** and **Include All option**. Save.
5. Edit Panel 4 and change the query to:
   ```
   sum by (endpoint) (rate(http_requests_total{endpoint=~"$endpoint"}[1m]))
   ```
Now a dropdown at the top filters the panel.

---

## 7. Add an alert

1. Edit **Panel 2 (Error rate)** → **Alert** tab → **New alert rule**.
2. Condition: **IS ABOVE** `0.1` (more than 10% errors).
3. Evaluate every `1m`, pending period `1m`.
4. Folder: create `Workshop`. Evaluation group: `shop`.
5. Save. Watch it under **Alerting → Alert rules**: it goes to *Pending*, then *Firing* because checkout fails about 15% of the time.

---

## 8. The debugging flow, live

1. **Error rate** panel is red → something is wrong.
2. **Payment errors** log panel → read the message: `payment failed: gateway timeout`.
3. Click the **trace_id** → Tempo opens the trace → `payment.charge` span is red.
4. In the trace, click **Logs for this span** to go back to the exact logs.

Metrics say **something** is wrong, logs say **what**, traces say **where**.

---

## 9. Save and share

- **Save dashboard** (top right).
- **Export → Export as JSON** to keep a copy or put it in Git.
- **Share → Snapshot** to share a read-only copy.

---

## Official docs and links

| Topic | Link |
|---|---|
| Grafana documentation | https://grafana.com/docs/grafana/latest/ |
| Build dashboards | https://grafana.com/docs/grafana/latest/dashboards/ |
| Panels and visualizations | https://grafana.com/docs/grafana/latest/panels-visualizations/ |
| Dashboard variables | https://grafana.com/docs/grafana/latest/dashboards/variables/ |
| Grafana Alerting | https://grafana.com/docs/grafana/latest/alerting/ |
| Grafana plugins | https://grafana.com/grafana/plugins/ |
| Ready-made dashboards | https://grafana.com/grafana/dashboards/ |
| Try Grafana online (Grafana Play) | https://play.grafana.org/ |
| Prometheus documentation | https://prometheus.io/docs/introduction/overview/ |
| PromQL basics | https://prometheus.io/docs/prometheus/latest/querying/basics/ |
| PromQL functions | https://prometheus.io/docs/prometheus/latest/querying/functions/ |
| Loki documentation | https://grafana.com/docs/loki/latest/ |
| LogQL | https://grafana.com/docs/loki/latest/query/ |
| Grafana Alloy | https://grafana.com/docs/alloy/latest/ |
| Tempo documentation | https://grafana.com/docs/tempo/latest/ |
| TraceQL | https://grafana.com/docs/tempo/latest/traceql/ |
| OpenTelemetry | https://opentelemetry.io/docs/ |
| OpenTelemetry Python | https://opentelemetry.io/docs/languages/python/ |
| Blackbox Exporter | https://github.com/prometheus/blackbox_exporter |
| Grafana Cloud Synthetic Monitoring | https://grafana.com/docs/grafana-cloud/testing/synthetic-monitoring/ |
| Docker Compose | https://docs.docker.com/compose/ |

Built for **Grafana & Friends Mumbai** by **Gangadhar Ure · CloudAdhar** · youtube.com/@cloudadhar
