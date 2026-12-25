"""Tests for Pydantic-validated typed ECHO tools and post-condition verifiers."""
from __future__ import annotations

from ultron.server import echo_settings, echo_tools


def test_registry_exports_valid_json_schemas():
    schemas = echo_tools.json_schemas()
    names = {s["function"]["name"] for s in schemas}
    assert {"set_mode", "set_mic", "set_dnd", "set_speaking", "create_folder", "write_file", "read_file", "rename_file", "arithmetic", "system_status"}.issubset(names)
    for schema in schemas:
        assert schema["type"] == "function"
        assert "parameters" in schema["function"]


def test_typed_validation_rejects_bad_args_and_unknown_tools():
    bad = echo_tools.execute("arithmetic", {"left": 1, "op": "power", "right": 2})
    assert not bad.ok and not bad.verified and "validation_error" in bad.verification_detail

    extra = echo_tools.execute("create_folder", {"name": "ok", "evil": True})
    assert not extra.ok and not extra.verified

    traversal = echo_tools.execute("create_folder", {"name": "../escape"})
    assert not traversal.ok and not traversal.verified

    unknown = echo_tools.execute("rm_rf_everything", {})
    assert not unknown.ok and unknown.verification_detail == "unregistered_tool"


def test_file_tools_verify_sha256_and_rename(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_tools, "_WORKSPACE", tmp_path)

    folder = echo_tools.execute("create_folder", {"name": "proj"})
    assert folder.ok and folder.verified and folder.llm_calls == 0

    write = echo_tools.execute("write_file", {"filename": "note.txt", "content": "ECHO verified text"})
    assert write.ok and write.verified and "sha256_match=True" in write.verification_detail

    read = echo_tools.execute("read_file", {"filename": "note.txt"})
    assert read.ok and read.verified and "ECHO verified text" in read.output

    renamed = echo_tools.execute("rename_file", {"src": "note.txt", "dst": "final.txt"})
    assert renamed.ok and renamed.verified
    assert not (tmp_path / "note.txt").exists() and (tmp_path / "final.txt").is_file()


def test_settings_tools_verify_persistence(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_settings, "_CONFIG", tmp_path / "echo-settings.json")

    assert echo_tools.execute("set_mode", {"mode": "hybrid"}).verified
    assert echo_tools.execute("set_mic", {"enabled": False}).verified
    assert echo_tools.execute("set_dnd", {"enabled": True}).verified
    assert echo_tools.execute("set_speaking", {"enabled": False}).verified

    saved = echo_settings.get()
    assert saved["mode"] == "hybrid"
    assert saved["mic_enabled"] is False
    assert saved["dnd"] is True
    assert saved["speaking_enabled"] is False


def test_arithmetic_and_system_status():
    res = echo_tools.execute("arithmetic", {"left": 12, "op": "plus", "right": 30})
    assert res.ok and res.verified and res.data["result"] == "42" and res.llm_calls == 0

    div0 = echo_tools.execute("arithmetic", {"left": 10, "op": "divided by", "right": 0})
    assert not div0.ok and div0.verified

    status = echo_tools.execute("system_status", {})
    assert status.ok and status.verified and "RAM:" in status.output
