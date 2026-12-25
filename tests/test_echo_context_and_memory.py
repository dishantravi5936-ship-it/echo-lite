"""Tests for ECHO screen context, reference resolution, proactivity, and SQLite memory."""
from __future__ import annotations

import pytest

from ultron.server.echo_context import ContextStore, capture_screen_context, suggest_next_step
from ultron.server.echo_memory import EchoMemory


def test_reference_resolution_and_no_guessing():
    store = ContextStore()
    store.record(
        "c1",
        items=[
            {"title": "First ML Course", "label": "red button"},
            {"title": "Second ML Course", "label": "blue button"},
            {"title": "Third ML Course", "label": "green link"},
        ],
        last_target={"title": "Second ML Course", "url": "https://example.com/2"},
    )
    assert store.resolve_reference("c1", "open that")["title"] == "Second ML Course"
    assert store.resolve_reference("c1", "the third one")["title"] == "Third ML Course"
    assert store.resolve_reference("c1", "click the blue button")["title"] == "Second ML Course"
    assert store.resolve_reference("c1", "the fifth one") is None
    assert store.resolve_reference("c2", "open that") is None


def test_screen_context_permission_gate():
    ctx = capture_screen_context(authorized=False)
    assert ctx.source == "denied"
    assert ctx.confidence == 0.0
    assert ctx.controls == []


def test_proactive_suggestion_suppressed_by_dnd_or_mic_off():
    assert suggest_next_step("read_file", dnd=False, mic_enabled=True) == "Want me to summarize it?"
    assert suggest_next_step("read_file", dnd=True, mic_enabled=True) is None
    assert suggest_next_step("read_file", dnd=False, mic_enabled=False) is None
    assert suggest_next_step("unknown_tool", dnd=False, mic_enabled=True) is None


def test_sqlite_memory_persists_across_restart_and_blocks_secrets(tmp_path):
    db = tmp_path / "echo-memory.db"
    mem1 = EchoMemory(db)
    mem1.set_pref("theme", "nebula-dark")
    rem = mem1.add_reminder("Call Sam", 20)
    fid = mem1.save_fact("Owner prefers dark mode")
    nid = mem1.add_note("ML Courses", "Top 5 comparison saved.")
    mem1.log_task("open notepad", ok=True, verified=True, summary="Opened Notepad.")

    # Simulate restart with a fresh instance pointing to the same SQLite file.
    mem2 = EchoMemory(db)
    assert mem2.get_pref("theme") == "nebula-dark"
    pending = mem2.list_reminders()
    assert len(pending) == 1 and pending[0]["text"] == "Call Sam"
    assert mem2.complete_reminder(rem["id"]) is True
    assert mem2.list_reminders() == []
    assert len(mem2.search_facts("dark mode")) == 1
    assert mem2.delete_fact(fid) is True
    assert len(mem2.search_notes("ML")) == 1 and nid > 0
    assert len(mem2.recent_tasks(5)) == 1

    # Secrets must be rejected before persistence.
    with pytest.raises(ValueError):
        mem2.save_fact("GEMINI_API_KEY=AIzaSy1234567890abcdefghijklmnopqrs")
    with pytest.raises(ValueError):
        mem2.set_pref("token", "sk-1234567890abcdefghijklmnop")
    with pytest.raises(ValueError):
        mem2.add_reminder("use password=supersecretvalue123", 5)
