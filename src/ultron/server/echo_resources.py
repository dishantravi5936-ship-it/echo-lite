"""Centralized hardware-aware resource manager for ECHO Lite."""
from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import threading
import time
from contextlib import contextmanager
from typing import Iterator

import psutil

_LOCK = threading.Lock()
_VRAM_OWNER = ""
_ACTIVE_INFERENCES = 0
_ACTIVE_MODEL = ""
_GPU_CACHE: tuple[float, dict] = (0.0, {})
_GPU_TTL_S = 2.0

_COLD_RAM_MB = int(os.environ.get("ULTRON_MIN_RAM_MB", "1800"))
_WARM_RAM_MB = 1024
_CRITICAL_RAM_MB = 600
_BROWSER_RAM_MB = 1200
_VISION_RAM_MB = 2100
_MIN_VRAM_FREE_MB = 300


def _cublas12_present() -> bool:
    for name in ("cublas64_12.dll",):
        try:
            ctypes.WinDLL(name)
            return True
        except OSError:
            pass
    return False


def cuda_capabilities() -> dict:
    """Report actual CUDA compatibility per backend without assuming toolkit == runtime."""
    pytorch_cuda = False
    try:
        import torch  # type: ignore[import-untyped]
        pytorch_cuda = bool(torch.cuda.is_available())
    except Exception:
        pass
    ct2_devices = 0
    try:
        import ctranslate2  # type: ignore[import-untyped]
        ct2_devices = int(ctranslate2.get_cuda_device_count())
    except Exception:
        pass
    gpu = _query_gpu()
    return {
        "gpu_detected": bool(gpu.get("gpu_name")),
        "ollama_gpu_capable": bool(gpu.get("gpu_name")) and bool(shutil.which("ollama") or os.path.isfile(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Ollama", "ollama.exe"))),
        "pytorch_cuda": pytorch_cuda,
        "ctranslate2_cuda_devices": ct2_devices,
        "cublas12_present": _cublas12_present(),
        "whisper_recommended_device": "cuda" if (ct2_devices > 0 and _cublas12_present()) else "cpu",
    }


def _query_gpu(force: bool = False) -> dict:
    global _GPU_CACHE
    now = time.monotonic()
    cached_at, cached = _GPU_CACHE
    if not force and cached and (now - cached_at) < _GPU_TTL_S:
        return dict(cached)
    result: dict = {
        "gpu_name": "",
        "vram_total_mb": 0,
        "vram_used_mb": 0,
        "vram_free_mb": 0,
        "gpu_util_percent": 0,
    }
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=3,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).strip()
        if out:
            first = out.splitlines()[0]
            name, total, used, free, util = [p.strip() for p in first.split(",", 4)]
            result = {
                "gpu_name": name,
                "vram_total_mb": int(float(total)),
                "vram_used_mb": int(float(used)),
                "vram_free_mb": int(float(free)),
                "gpu_util_percent": int(float(util)),
            }
    except Exception:
        pass
    _GPU_CACHE = (now, result)
    return dict(result)


def pressure_level(ram_available_mb: float) -> str:
    if ram_available_mb < _CRITICAL_RAM_MB:
        return "critical"
    if ram_available_mb < _COLD_RAM_MB:
        return "elevated"
    return "ok"


def recommend_backend(vram_free_mb: int, ram_available_mb: float) -> str:
    if vram_free_mb >= 2800 and ram_available_mb >= _WARM_RAM_MB:
        return "cuda"
    return "cpu"


@contextmanager
def track_inference(model: str) -> Iterator[None]:
    """Track active inference so idle model unloading never interrupts a response."""
    global _ACTIVE_INFERENCES, _ACTIVE_MODEL
    with _LOCK:
        _ACTIVE_INFERENCES += 1
        _ACTIVE_MODEL = model
    try:
        yield
    finally:
        with _LOCK:
            _ACTIVE_INFERENCES = max(0, _ACTIVE_INFERENCES - 1)
            if _ACTIVE_INFERENCES == 0:
                _ACTIVE_MODEL = ""


def active_inference_count() -> int:
    with _LOCK:
        return _ACTIVE_INFERENCES


def can_unload_idle() -> bool:
    """Only allow idle model eviction when no response is currently streaming."""
    return active_inference_count() == 0


def vram_owner() -> str:
    """Return the current exclusive VRAM owner ('llm', 'vision', 'stt', or '')."""
    with _LOCK:
        return _VRAM_OWNER


@contextmanager
def vram_slot(owner: str) -> Iterator[bool]:
    """Enforce single-model VRAM mutual exclusion (e.g. LLM and vision never overlap).

    Yields True if the slot was acquired (or already held by the same owner),
    False if another GPU workload currently holds VRAM.
    """
    global _VRAM_OWNER
    acquired = False
    with _LOCK:
        if not _VRAM_OWNER or _VRAM_OWNER == owner:
            was_empty = not _VRAM_OWNER
            _VRAM_OWNER = owner
            acquired = True
        else:
            was_empty = False
    try:
        yield acquired
    finally:
        if acquired and was_empty:
            with _LOCK:
                if _VRAM_OWNER == owner:
                    _VRAM_OWNER = ""


def snapshot(force_gpu: bool = False) -> dict:
    vm = psutil.virtual_memory()
    proc = psutil.Process()
    mem = proc.memory_info()
    avail_mb = vm.available / 2**20
    gpu = _query_gpu(force=force_gpu)
    with _LOCK:
        active = _ACTIVE_INFERENCES
        model = _ACTIVE_MODEL
        owner = _VRAM_OWNER
    return {
        "ram_total_mb": round(vm.total / 2**20),
        "ram_available_mb": round(avail_mb),
        "ram_used_percent": round(vm.percent, 1),
        "process_rss_mb": round(mem.rss / 2**20),
        "process_private_mb": round(getattr(mem, "private", mem.rss) / 2**20),
        **gpu,
        "pressure_level": pressure_level(avail_mb),
        "active_inferences": active,
        "active_model": model,
        "vram_owner": owner,
        "recommended_backend": recommend_backend(gpu["vram_free_mb"], avail_mb),
    }


def can_admit(
    kind: str,
    *,
    model_warm: bool = False,
    ram_available_mb: float | None = None,
    vram_free_mb: int | None = None,
) -> tuple[bool, str]:
    """Resource-aware admission control returning (allowed, reason)."""
    if ram_available_mb is None:
        ram_available_mb = psutil.virtual_memory().available / 2**20
    level = pressure_level(ram_available_mb)

    if kind == "local_inference":
        if level == "critical":
            return False, f"Critical memory pressure ({ram_available_mb:.0f} MiB free)."
        needed = _WARM_RAM_MB if model_warm else _COLD_RAM_MB
        if ram_available_mb < needed:
            state = "warm" if model_warm else "cold"
            return False, f"Insufficient free RAM for {state} local inference ({ram_available_mb:.0f} < {needed} MiB)."
        if not model_warm and vram_free_mb is not None and 0 < vram_free_mb < _MIN_VRAM_FREE_MB:
            return False, f"Insufficient free GPU VRAM ({vram_free_mb} MiB free)."
        return True, "ok"

    if kind == "browser":
        if ram_available_mb < _BROWSER_RAM_MB:
            return False, f"Available memory is too low to start the controlled browser ({ram_available_mb:.0f} < {_BROWSER_RAM_MB} MiB)."
        return True, "ok"

    if kind == "vision":
        if ram_available_mb < _VISION_RAM_MB:
            return False, f"Local image interpretation requires at least {_VISION_RAM_MB} MiB free RAM ({ram_available_mb:.0f} MiB free)."
        return True, "ok"

    return True, "ok"
