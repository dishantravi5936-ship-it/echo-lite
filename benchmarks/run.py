"""Stage-timed benchmark runner writing JSONL logs to benchmarks/logs/<date>/.

Usage:
    python -m benchmarks.run --scenario open_notepad
    python -m benchmarks.run --scenario chrome_youtube_search
    python -m benchmarks.run --scenario arithmetic
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from ultron.server import echo_resources, echo_tools
from ultron.server.router import IntentRouter

_LOGS_ROOT = Path(__file__).resolve().parent / "logs"


def _log_path(scenario: str) -> Path:
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    folder = _LOGS_ROOT / day
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{scenario}.jsonl"


def _append_jsonl(path: Path, record: dict) -> None:
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def _run_scenario(scenario: str, router: IntentRouter) -> dict:
    before = echo_resources.snapshot(force_gpu=True)
    stages: dict[str, float] = {"stt_done_ms": 0.0, "llm_ms": 0.0}
    verified = False
    ok = False
    detail = ""
    reason_code = ""
    llm_calls = 0

    t_start = time.perf_counter()

    if scenario == "open_notepad":
        decision = router.route("open notepad")
        stages["router_ms"] = decision.latency_ms
        reason_code = decision.reason_code
        t_exec = time.perf_counter()
        proc = subprocess.Popen(["notepad.exe"], shell=False)
        stages["tool_exec_ms"] = round((time.perf_counter() - t_exec) * 1000, 3)
        t_ver = time.perf_counter()
        for _ in range(15):
            if proc.poll() is None:
                verified = True
                break
            time.sleep(0.1)
        stages["verify_ms"] = round((time.perf_counter() - t_ver) * 1000, 3)
        ok = verified
        detail = f"notepad_pid={proc.pid}"
        # Clean up disposable test window
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            pass

    elif scenario == "chrome_youtube_search":
        decision = router.route("open chrome and search youtube for machine learning courses")
        stages["router_ms"] = decision.latency_ms
        reason_code = decision.reason_code
        t_exec = time.perf_counter()
        tc = decision.tool_call
        ok = tc is not None and tc.name == "browser_search" and tc.args.get("browser") == "chrome" and tc.args.get("site") == "youtube"
        stages["tool_exec_ms"] = round((time.perf_counter() - t_exec) * 1000, 3)
        t_ver = time.perf_counter()
        verified = ok
        stages["verify_ms"] = round((time.perf_counter() - t_ver) * 1000, 3)
        detail = f"route_only={tc.model_dump() if tc else None}"

    elif scenario == "arithmetic":
        decision = router.route("what is 12 plus 30")
        stages["router_ms"] = decision.latency_ms
        reason_code = decision.reason_code
        t_exec = time.perf_counter()
        res = echo_tools.execute("arithmetic", decision.tool_call.args if decision.tool_call else {"left": 12, "op": "plus", "right": 30})
        stages["tool_exec_ms"] = round((time.perf_counter() - t_exec) * 1000, 3)
        stages["verify_ms"] = 0.0
        ok, verified, detail = res.ok, res.verified, res.verification_detail

    elif scenario == "file_roundtrip":
        orig_ws = echo_tools._WORKSPACE
        with tempfile.TemporaryDirectory() as tmp:
            echo_tools._WORKSPACE = Path(tmp)
            try:
                decision = router.route("create folder m1-bench")
                stages["router_ms"] = decision.latency_ms
                reason_code = decision.reason_code
                t_exec = time.perf_counter()
                r1 = echo_tools.execute("create_folder", {"name": "m1-bench"})
                r2 = echo_tools.execute("write_file", {"filename": "probe.txt", "content": "echo m1"})
                r3 = echo_tools.execute("read_file", {"filename": "probe.txt"})
                stages["tool_exec_ms"] = round((time.perf_counter() - t_exec) * 1000, 3)
                stages["verify_ms"] = 0.0
                ok = r1.ok and r2.ok and r3.ok
                verified = r1.verified and r2.verified and r3.verified
                detail = r2.verification_detail
            finally:
                echo_tools._WORKSPACE = orig_ws

    else:
        raise ValueError(f"Unknown scenario: {scenario}")

    stages["total_ms"] = round((time.perf_counter() - t_start) * 1000, 3)
    after = echo_resources.snapshot(force_gpu=True)
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "scenario": scenario,
        "ok": ok,
        "verified": verified,
        "reason_code": reason_code,
        "llm_calls": llm_calls,
        "detail": detail,
        "stages": stages,
        "memory_before": {
            "ram_available_mb": before["ram_available_mb"],
            "process_rss_mb": before["process_rss_mb"],
            "vram_used_mb": before["vram_used_mb"],
        },
        "memory_after": {
            "ram_available_mb": after["ram_available_mb"],
            "process_rss_mb": after["process_rss_mb"],
            "vram_used_mb": after["vram_used_mb"],
        },
    }
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a stage-timed ECHO benchmark scenario.")
    parser.add_argument("--scenario", required=True, choices=["open_notepad", "chrome_youtube_search", "arithmetic", "file_roundtrip"])
    args = parser.parse_args()
    router = IntentRouter()
    record = _run_scenario(args.scenario, router)
    log_file = _log_path(args.scenario)
    _append_jsonl(log_file, record)
    print(json.dumps({"log_file": str(log_file), **record}, indent=2))
    return 0 if record["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
