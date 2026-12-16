"""Run reproducible Operations Benchmark against a live CampusMind API URL.

Usage:
  python scripts/benchmark_ops.py --url http://127.0.0.1:8080
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request


def fetch_json(url: str, method: str = "GET", payload: bytes | None = None):
    req = urllib.request.Request(
        url,
        data=payload,
        method=method,
        headers={"Content-Type": "application/json"} if payload else {},
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read().decode("utf-8")
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return resp.status, elapsed_ms, json.loads(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    args = parser.parse_args()
    base = args.url.rstrip("/")

    report = {"target": base, "checks": []}
    for path in ["/healthz", "/api/health", "/api/buildings", "/api/campus/overview", "/api/predictions/metrics"]:
        status, ms, _ = fetch_json(base + path)
        report["checks"].append({"endpoint": path, "status": status, "roundtrip_ms": ms})

    _, bench_ms, bench_data = fetch_json(base + "/api/ops/benchmark", method="POST", payload=b"{}")
    report["db_index_benchmark"] = {**bench_data, "http_roundtrip_ms": bench_ms}

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
