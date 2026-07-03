import contextvars
import json
import logging
import time
import uuid

from prometheus_client import Counter, Histogram, Gauge
from starlette.middleware.base import BaseHTTPMiddleware

# Metric declarations at module scope
requests_total = Counter(
    "requests_total",
    "Total HTTP requests",
    ["path", "status"]
)

request_latency_seconds = Histogram(
    "request_latency_seconds",
    "Request latency in seconds",
    ["path"]
)

inflight_requests = Gauge(
    "inflight_requests",
    "In-flight requests"
)

# ContextVar to store request ID across the request lifecycle
request_id_var = contextvars.ContextVar("request_id", default="")

logger = logging.getLogger("m11.api")

class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        req_id = uuid.uuid4().hex
        request_id_var.set(req_id)
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        return response

class StructuredLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        start_time = time.time()
        response = await call_next(request)
        duration = time.time() - start_time
        
        log_entry = {
            "request_id": request_id_var.get(),
            "path": request.url.path,
            "status": response.status_code,
            "latency_ms": round((duration * 1000), 2)
        }
        logger.info(json.dumps(log_entry))
        return response

class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        is_metrics = request.url.path in ["/metrics", "/metrics/"]
        
        if not is_metrics:
            inflight_requests.inc()
            
        start_time = time.time()
        response = None
        try:
            response = await call_next(request)
            return response
        finally:
            duration = time.time() - start_time
            if not is_metrics and response is not None:
                inflight_requests.dec()
                requests_total.labels(path=request.url.path, status=str(response.status_code)).inc()
                request_latency_seconds.labels(path=request.url.path).observe(duration)