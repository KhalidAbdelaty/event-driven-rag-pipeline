"""
Prometheus metrics for monitoring
"""

from prometheus_client import Counter, Histogram, Gauge, generate_latest, REGISTRY
from fastapi import Request, Response
from fastapi.responses import PlainTextResponse
import time


# Define metrics
query_counter = Counter(
    'queries_total',
    'Total number of queries',
    ['status']
)

query_latency = Histogram(
    'query_latency_seconds',
    'Query latency in seconds',
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0]
)

cache_hits = Counter(
    'cache_hits_total',
    'Total cache hits'
)

cache_misses = Counter(
    'cache_misses_total',
    'Total cache misses'
)

active_requests = Gauge(
    'active_requests',
    'Number of active requests'
)

document_uploads = Counter(
    'document_uploads_total',
    'Total document uploads',
    ['status']
)

database_chunks = Gauge(
    'database_chunks_total',
    'Total chunks in database'
)


async def metrics_endpoint(request: Request):
    """Prometheus metrics endpoint."""
    return PlainTextResponse(generate_latest(REGISTRY))


class MetricsMiddleware:
    """Middleware to track request metrics."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        # Track active requests
        active_requests.inc()

        # Track latency
        start_time = time.time()

        try:
            await self.app(scope, receive, send)
        finally:
            # Decrement active requests
            active_requests.dec()

            # Record latency
            latency = time.time() - start_time
            if scope["path"].startswith("/query"):
                query_latency.observe(latency)
