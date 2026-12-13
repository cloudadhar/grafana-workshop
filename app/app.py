"""
CloudAdhar Shop - a tiny demo app for the Observability workshop.

It produces all three signals:
  * METRICS -> exposed on /metrics for Prometheus to scrape
  * LOGS    -> JSON lines on stdout, collected by Grafana Alloy and sent to Loki
  * TRACES  -> sent with OpenTelemetry (OTLP) to Tempo

Every log line carries the trace_id, so in Grafana you can jump from a log
line straight to its trace.
"""
import json
import logging
import os
import random
import sys
import time

from flask import Flask, Response, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Status, StatusCode

SERVICE_NAME = os.getenv("SERVICE_NAME", "cloudadhar-shop")
OTLP_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://tempo:4318")

# ---------------------------------------------------------------- traces
provider = TracerProvider(resource=Resource.create({"service.name": SERVICE_NAME}))
provider.add_span_processor(
    BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{OTLP_ENDPOINT}/v1/traces"))
)
trace.set_tracer_provider(provider)
tracer = trace.get_tracer(__name__)


# ---------------------------------------------------------------- logs (JSON)
class JsonFormatter(logging.Formatter):
    def format(self, record):
        span_ctx = trace.get_current_span().get_span_context()
        entry = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname.lower(),
            "service": SERVICE_NAME,
            "msg": record.getMessage(),
        }
        if span_ctx.is_valid:
            entry["trace_id"] = format(span_ctx.trace_id, "032x")
        entry.update(getattr(record, "extra_fields", {}))
        return json.dumps(entry)


handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
log = logging.getLogger("shop")
log.setLevel(logging.INFO)
log.addHandler(handler)
log.propagate = False
logging.getLogger("werkzeug").setLevel(logging.WARNING)


def log_event(level, msg, **fields):
    log.log(level, msg, extra={"extra_fields": fields})


# ---------------------------------------------------------------- metrics
REQUESTS = Counter(
    "http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"]
)
LATENCY = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["endpoint"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5),
)
IN_PROGRESS = Gauge("http_requests_in_progress", "Requests currently being served")
ORDERS = Counter("shop_orders_total", "Orders placed", ["result"])

# ---------------------------------------------------------------- app
app = Flask(__name__)
FlaskInstrumentor().instrument_app(app, excluded_urls="metrics,health")

PRODUCTS = [
    {"id": 1, "name": "AWS Hoodie", "price": 1499},
    {"id": 2, "name": "Kubernetes Mug", "price": 499},
    {"id": 3, "name": "Grafana Sticker Pack", "price": 199},
    {"id": 4, "name": "DevOps Notebook", "price": 349},
]


@app.before_request
def start_timer():
    g.start = time.perf_counter()
    if request.path not in ("/metrics", "/health"):
        IN_PROGRESS.inc()


@app.after_request
def record(response):
    if request.path in ("/metrics", "/health"):
        return response
    IN_PROGRESS.dec()
    duration = time.perf_counter() - g.start
    endpoint = request.url_rule.rule if request.url_rule else "unknown"
    REQUESTS.labels(request.method, endpoint, str(response.status_code)).inc()
    LATENCY.labels(endpoint).observe(duration)
    level = logging.ERROR if response.status_code >= 500 else logging.INFO
    log_event(
        level,
        "request completed",
        method=request.method,
        endpoint=endpoint,
        status=response.status_code,
        duration_ms=round(duration * 1000, 1),
    )
    return response


@app.route("/")
def home():
    return jsonify(service=SERVICE_NAME, endpoints=["/api/products", "/api/checkout", "/api/slow"])


@app.route("/health")
def health():
    return "ok"


@app.route("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


@app.route("/api/products")
def products():
    with tracer.start_as_current_span("db.query.products") as span:
        span.set_attribute("db.system", "postgresql")
        span.set_attribute("db.statement", "SELECT * FROM products")
        time.sleep(random.uniform(0.01, 0.08))
    return jsonify(PRODUCTS)


@app.route("/api/checkout", methods=["GET", "POST"])
def checkout():
    product = random.choice(PRODUCTS)
    with tracer.start_as_current_span("inventory.check") as span:
        span.set_attribute("product.id", product["id"])
        time.sleep(random.uniform(0.02, 0.1))

    with tracer.start_as_current_span("payment.charge") as span:
        span.set_attribute("payment.amount", product["price"])
        time.sleep(random.uniform(0.05, 0.3))
        if random.random() < 0.15:  # ~15% of payments fail
            span.set_status(Status(StatusCode.ERROR, "payment gateway timeout"))
            ORDERS.labels("failed").inc()
            log_event(logging.ERROR, "payment failed: gateway timeout", product=product["name"])
            return jsonify(error="payment failed"), 500

    ORDERS.labels("success").inc()
    log_event(logging.INFO, "order placed", product=product["name"], amount=product["price"])
    return jsonify(status="ok", product=product)


@app.route("/api/slow")
def slow():
    with tracer.start_as_current_span("report.generate"):
        time.sleep(random.uniform(0.8, 2.0))
    log_event(logging.WARNING, "slow report generated")
    return jsonify(status="done")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
