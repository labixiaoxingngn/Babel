"""
Babel Middleware — API 中间件

- 请求日志
- 性能监控
- 速率限制
- 请求ID追踪
- CORS
"""

import time, logging, uuid
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """请求日志中间件"""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = str(uuid.uuid4())[:8]
        start = time.time()
        response = await call_next(request)
        elapsed = (time.time() - start) * 1000
        logger.info(f"[{request_id}] {request.method} {request.url.path} → {response.status_code} ({elapsed:.0f}ms)")
        response.headers["X-Request-ID"] = request_id
        return response


class RateLimiter:
    """简易速率限制器"""

    def __init__(self, max_requests: int = 60, window_seconds: float = 60.0):
        self._max = max_requests; self._window = window_seconds
        self._clients: Dict[str, list] = {}

    def is_allowed(self, client_id: str) -> bool:
        now = time.time()
        if client_id not in self._clients:
            self._clients[client_id] = []
        self._clients[client_id] = [t for t in self._clients[client_id] if now - t < self._window]
        if len(self._clients[client_id]) >= self._max:
            return False
        self._clients[client_id].append(now)
        return True

    def get_remaining(self, client_id: str) -> int:
        return self._max - len(self._clients.get(client_id, []))


class PerformanceMonitor:
    """性能监控"""

    def __init__(self):
        self._metrics: Dict[str, list] = {"translate": [], "attach": [], "health": []}

    def record(self, endpoint: str, latency_ms: float, status: int):
        if endpoint in self._metrics:
            self._metrics[endpoint].append((time.time(), latency_ms, status))
            if len(self._metrics[endpoint]) > 1000:
                self._metrics[endpoint] = self._metrics[endpoint][-500:]

    def get_stats(self, endpoint: str = None) -> Dict:
        if endpoint: return self._endpoint_stats(endpoint)
        return {ep: self._endpoint_stats(ep) for ep in self._metrics}

    def _endpoint_stats(self, ep: str) -> Dict:
        data = self._metrics.get(ep, [])
        if not data: return {"calls": 0}
        latencies = [d[1] for d in data]; errors = sum(1 for d in data if d[2] >= 400)
        return {"calls": len(data), "avg_ms": sum(latencies)/len(latencies),
                "min_ms": min(latencies), "max_ms": max(latencies), "errors": errors}
