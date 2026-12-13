# Query Cheat Sheet: PromQL · LogQL · TraceQL

## PromQL (Prometheus – metrics)

**Basics: how to read a query**

```
rate( http_requests_total{status="500"} [1m] )
 │          │                │            │
 │       metric name      label filter   time window
 function
```

| Goal | Query |
|---|---|
| Raw counter (always goes up) | `http_requests_total` |
| Filter by label | `http_requests_total{endpoint="/api/checkout"}` |
| Regex filter (all 5xx) | `http_requests_total{status=~"5.."}` |
| Requests per second | `rate(http_requests_total[1m])` |
| Total RPS (one line) | `sum(rate(http_requests_total[1m]))` |
| RPS per endpoint | `sum by (endpoint) (rate(http_requests_total[1m]))` |
| Error rate (%) | `sum(rate(http_requests_total{status=~"5.."}[1m])) / sum(rate(http_requests_total[1m])) * 100` |
| p95 latency | `histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))` |
| p95 per endpoint | `histogram_quantile(0.95, sum by (le, endpoint) (rate(http_request_duration_seconds_bucket[5m])))` |
| Average latency | `sum(rate(http_request_duration_seconds_sum[5m])) / sum(rate(http_request_duration_seconds_count[5m]))` |
| Orders in last hour | `sum(increase(shop_orders_total{result="success"}[1h]))` |
| Is the target up? | `up` |
| Requests in flight (gauge) | `http_requests_in_progress` |
| Service graph (from Tempo) | `traces_service_graph_request_total` |

**Remember:**

- **Counter** (only goes up) → always wrap it in `rate()` or `increase()`
- **Gauge** (goes up and down) → use it directly
- **Histogram** → `histogram_quantile()` over the `_bucket` series, and always keep `le` in `sum by`

---

## LogQL (Loki – logs)

**Basics:** `{stream selector}  | pipeline`

| Goal | Query |
|---|---|
| All app logs | `{service="app"}` |
| Logs of every container | `{container=~".+"}` |
| Line contains text | `{service="app"} \|= "payment"` |
| Line does NOT contain | `{service="app"} != "products"` |
| Regex match | `{service="app"} \|~ "timeout\|failed"` |
| Parse JSON, filter on a field | `{service="app"} \| json \| level="error"` |
| Slow requests | `{service="app"} \| json \| duration_ms > 500` |
| Pretty output | `{service="app"} \| json \| line_format "{{.status}} {{.endpoint}} {{.duration_ms}}ms"` |
| Find one trace's logs | `{service="app"} \|= "<trace_id>"` |

**Metric queries from logs:**

| Goal | Query |
|---|---|
| Log lines per second | `rate({service="app"}[1m])` |
| Errors per second | `sum(rate({service="app"} \| json \| level="error" [1m]))` |
| Error count by endpoint (5 min) | `sum by (endpoint) (count_over_time({service="app"} \| json \| status >= 500 [5m]))` |
| p95 latency from logs | `quantile_over_time(0.95, {service="app"} \| json \| unwrap duration_ms [5m])` |

---

## TraceQL (Tempo – traces)

**Basics:** `{ conditions on a span }`

| Goal | Query |
|---|---|
| All traces of the app | `{ resource.service.name = "cloudadhar-shop" }` |
| Failed traces | `{ status = error }` |
| Slow traces | `{ duration > 500ms }` |
| A specific span | `{ name = "payment.charge" }` |
| Slow payments | `{ name = "payment.charge" && duration > 200ms }` |
| By HTTP route | `{ span.http.route = "/api/checkout" }` |
| By HTTP status | `{ span.http.status_code >= 500 }` |
| By custom attribute | `{ span.payment.amount > 1000 }` |
| Slow OR failed | `{ duration > 1s \|\| status = error }` |
| Trace has both spans | `{ name = "inventory.check" } && { name = "payment.charge" }` |

**Scopes:** `resource.` = attributes of the service · `span.` = attributes of one span · plain words like `name`, `duration` and `status` are built-in.

---

## The debugging flow (metrics → logs → traces)

1. **Metrics** tell you *something is wrong*: the error rate jumped.
2. **Logs** tell you *what went wrong*: "payment failed: gateway timeout".
3. **Traces** tell you *where it went wrong*: the `payment.charge` span is slow or red.

In Grafana: log line → **View trace** → span → **Logs for this span**.

---

## Synthetic monitoring (Blackbox Exporter)

A robot user checks the app from the outside every 5 seconds. Each check gives `probe_success` (1 = passed, 0 = failed).

| Goal | Query |
|---|---|
| Is each check passing right now? | `probe_success{job=~"synthetic.*"}` |
| Checks that are failing | `probe_success == 0` |
| Checkout success % over 5 min | `avg_over_time(probe_success{job="synthetic-checkout"}[5m])` |
| How long each check takes | `probe_duration_seconds{job=~"synthetic.*"}` |
| HTTP status the probe got | `probe_http_status_code` |

**Alert idea:** fire when `avg_over_time(probe_success{job="synthetic-checkout"}[5m]) < 0.9` (checkout fails for more than 10% of checks).

Try it yourself: `curl "http://localhost:9115/probe?target=http://app:5000/health&module=http_2xx"`

