"""Repeatable ECHO Lite benchmark harness recording latency, verification rate, RAM, and VRAM."""
from __future__ import annotations

import argparse
import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from ultron.server import echo_planner, echo_resources, echo_tools


def _git_head() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True, timeout=5).strip()
    except Exception:
        return "unknown"


def _stats(samples_ms: list[float]) -> dict:
    ordered = sorted(samples_ms)
    p95_idx = min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))
    return {
        "n": len(ordered),
        "avg_ms": round(statistics.mean(ordered), 3),
        "median_ms": round(statistics.median(ordered), 3),
        "p95_ms": round(ordered[p95_idx], 3),
    }


def _bench(fn, n: int = 10) -> tuple[dict, float, float]:
    samples = []
    ok_count = 0
    verified_count = 0
    for _ in range(n):
        t0 = time.perf_counter()
        result = fn()
        samples.append((time.perf_counter() - t0) * 1000)
        if getattr(result, "ok", bool(result)):
            ok_count += 1
        if getattr(result, "verified", True):
            verified_count += 1
    return _stats(samples), ok_count / n, verified_count / n


def run_benchmark(n: int = 10) -> dict:
    snap_before = echo_resources.snapshot(force_gpu=True)
    orig_ws = echo_tools._WORKSPACE
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        echo_tools._WORKSPACE = Path(tmp)
        counter = {"w": 0}

        def _write_fresh():
            counter["w"] += 1
            return echo_tools.execute("write_file", {"filename": f"bench-{counter['w']}.txt", "content": "ECHO benchmark payload"})

        try:
            echo_tools.execute("write_file", {"filename": "bench-read.txt", "content": "ECHO benchmark payload"})
            for name, fn in [
                ("intent_classify", lambda: echo_planner.classify_intent("Open Chrome and search YouTube for CUDA optimization")),
                ("tool_arithmetic", lambda: echo_tools.execute("arithmetic", {"left": 12, "op": "plus", "right": 30})),
                ("tool_create_folder", lambda: echo_tools.execute("create_folder", {"name": "bench-dir"})),
                ("tool_write_file", _write_fresh),
                ("tool_read_file", lambda: echo_tools.execute("read_file", {"filename": "bench-read.txt"})),
                ("tool_system_status", lambda: echo_tools.execute("system_status", {})),
            ]:
                timing, ok_rate, ver_rate = _bench(fn, n=n)
                results[name] = {
                    **timing,
                    "ok_rate": round(ok_rate, 3),
                    "verified_rate": round(ver_rate, 3),
                    "llm_calls": 0,
                }
        finally:
            echo_tools._WORKSPACE = orig_ws
    snap_after = echo_resources.snapshot(force_gpu=True)
    return {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "git_head": _git_head(),
        "os": platform.platform(),
        "python": sys.version.split()[0],
        "snapshot_before": snap_before,
        "snapshot_after": snap_after,
        "tools_registered": echo_tools.list_tools(),
        "benchmarks": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run ECHO Lite deterministic tool and resource benchmarks.")
    parser.add_argument("-n", type=int, default=10, help="Samples per benchmark")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output path")
    args = parser.parse_args()
    report = run_benchmark(n=max(1, args.n))
    payload = json.dumps(report, indent=2)
    if args.out:
        args.out.write_text(payload, encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
