"""Operational telemetry & live diagnostics tracker (Operate pillar)."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import threading
import time
from typing import Any


class OpsTracker:
    def __init__(self, max_events: int = 200) -> None:
        self._lock = threading.Lock()
        self.started_at = datetime.now(timezone.utc)
        self.started_mono = time.monotonic()
        self.recent_requests: deque[dict[str, Any]] = deque(maxlen=max_events)
        self.total_requests: int = 0
        self.error_requests: int = 0
        self.validation_errors: int = 0
        self.latencies_ms: deque[float] = deque(maxlen=500)

    def record(self, method: str, path: str, status_code: int, latency_ms: float, error_detail: str | None = None) -> None:
        with self._lock:
            self.total_requests += 1
            if status_code >= 400:
                self.error_requests += 1
            if status_code == 422:
                self.validation_errors += 1
            self.latencies_ms.append(latency_ms)
            self.recent_requests.appendleft(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                    "method": method,
                    "path": path,
                    "status_code": status_code,
                    "latency_ms": round(latency_ms, 2),
                    "error_detail": error_detail,
                }
            )

    def summary(self) -> dict[str, Any]:
        with self._lock:
            lats = sorted(self.latencies_ms)
            n = len(lats)
            avg = sum(lats) / n if n else 0.0
            p95 = lats[min(n - 1, int(n * 0.95))] if n else 0.0
            error_rate = (self.error_requests / max(self.total_requests, 1)) * 100.0
            return {
                "uptime_seconds": round(time.monotonic() - self.started_mono, 1),
                "started_at": self.started_at.isoformat().replace("+00:00", "Z"),
                "total_requests": self.total_requests,
                "error_requests": self.error_requests,
                "validation_errors": self.validation_errors,
                "error_rate_pct": round(error_rate, 2),
                "avg_latency_ms": round(avg, 2),
                "p95_latency_ms": round(p95, 2),
                "recent_requests": list(self.recent_requests)[:40],
            }


_tracker: OpsTracker | None = None


def get_ops_tracker() -> OpsTracker:
    global _tracker
    if _tracker is None:
        _tracker = OpsTracker()
    return _tracker
