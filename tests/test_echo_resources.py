"""Tests for the centralized ECHO hardware-aware resource manager."""
from __future__ import annotations

from ultron.server import echo_resources


def test_pressure_levels():
    assert echo_resources.pressure_level(500) == "critical"
    assert echo_resources.pressure_level(1200) == "elevated"
    assert echo_resources.pressure_level(3000) == "ok"


def test_recommend_backend_cuda_vs_cpu():
    assert echo_resources.recommend_backend(vram_free_mb=4000, ram_available_mb=2000) == "cuda"
    assert echo_resources.recommend_backend(vram_free_mb=1000, ram_available_mb=2000) == "cpu"
    assert echo_resources.recommend_backend(vram_free_mb=4000, ram_available_mb=500) == "cpu"


def test_admission_control_respects_thresholds():
    ok, _ = echo_resources.can_admit("local_inference", model_warm=False, ram_available_mb=2200, vram_free_mb=4000)
    assert ok

    ok, reason = echo_resources.can_admit("local_inference", model_warm=False, ram_available_mb=1200, vram_free_mb=4000)
    assert not ok and "cold" in reason

    ok, _ = echo_resources.can_admit("local_inference", model_warm=True, ram_available_mb=1200)
    assert ok

    ok, reason = echo_resources.can_admit("local_inference", model_warm=True, ram_available_mb=400)
    assert not ok and "Critical" in reason

    ok, _ = echo_resources.can_admit("local_inference", model_warm=False, ram_available_mb=3000, vram_free_mb=100)
    assert not ok

    assert not echo_resources.can_admit("browser", ram_available_mb=900)[0]
    assert echo_resources.can_admit("browser", ram_available_mb=1500)[0]
    assert not echo_resources.can_admit("vision", ram_available_mb=1800)[0]
    assert echo_resources.can_admit("vision", ram_available_mb=2400)[0]


def test_active_inference_blocks_idle_unload():
    assert echo_resources.can_unload_idle()
    with echo_resources.track_inference("qwen3.5:4b"):
        assert echo_resources.active_inference_count() == 1
        assert not echo_resources.can_unload_idle()
        assert echo_resources.snapshot()["active_model"] == "qwen3.5:4b"
    assert echo_resources.active_inference_count() == 0
    assert echo_resources.can_unload_idle()


def test_cuda_capabilities_reports_backend_flags():
    caps = echo_resources.cuda_capabilities()
    for key in ("gpu_detected", "ollama_gpu_capable", "pytorch_cuda", "ctranslate2_cuda_devices", "cublas12_present", "whisper_recommended_device"):
        assert key in caps
    assert caps["whisper_recommended_device"] in {"cuda", "cpu"}


def test_vram_slot_mutual_exclusion():
    assert echo_resources.vram_owner() == ""
    with echo_resources.vram_slot("llm") as acquired_llm:
        assert acquired_llm is True
        assert echo_resources.vram_owner() == "llm"
        # Same owner may re-enter; competing vision workload is blocked.
        with echo_resources.vram_slot("llm") as reentered:
            assert reentered is True
        with echo_resources.vram_slot("vision") as acquired_vision:
            assert acquired_vision is False
        assert echo_resources.vram_owner() == "llm"
    assert echo_resources.vram_owner() == ""
