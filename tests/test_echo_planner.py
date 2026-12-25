"""Tests for ECHO intent classification, bounded multi-step planner, file ops, and browser tabs."""
from __future__ import annotations

from ultron.server import echo_actions, echo_planner


def test_classify_intent():
    assert echo_planner.classify_intent("What is CUDA?") == "ANSWER"
    assert echo_planner.classify_intent("Suggest ways to organize my files") == "SUGGEST"
    assert echo_planner.classify_intent("Help me complete this form") == "ASSIST"
    assert echo_planner.classify_intent("Open Chrome and search YouTube for Python") == "EXECUTE"
    assert echo_planner.classify_intent("Create folder demo") == "EXECUTE"


def test_split_steps_preserves_atomic_and_caps_count():
    atomic = "Open Chrome and search YouTube for CUDA optimization"
    assert echo_planner.split_steps(atomic) == [atomic]

    compound = echo_planner.split_steps("Create folder alpha, then create folder beta, and system status")
    assert len(compound) == 3
    assert compound[0] == "Create folder alpha"

    many = "open a; open b; open c; open d; open e; open f; open g"
    assert len(echo_planner.split_steps(many)) == 5


def test_destructive_step_requires_approval_with_no_side_effect():
    executed = []

    def handler(_conv, step, _said, _run_tool):
        executed.append(step)
        return "done"

    report = echo_planner.execute_plan(
        "c1",
        ["Create folder safe", "Delete file report.txt", "Open Notepad"],
        "",
        lambda *a: "",
        handler,
    )
    assert executed == ["Create folder safe"]
    assert report["completed_steps"] == 1
    assert report["results"][1]["status"] == "approval_required"
    assert len(report["results"]) == 2


def test_plan_cancellation_stops_remaining_steps():
    executed = []

    def handler(_conv, step, _said, _run_tool):
        executed.append(step)
        echo_planner.cancel_active()
        return f"ran {step}"

    report = echo_planner.execute_plan("c1", ["step 1", "step 2", "step 3"], "", lambda *a: "", handler)
    assert executed == ["step 1"]
    assert report["results"][1]["status"] == "cancelled"
    assert report["completed_steps"] == 1


def test_safe_file_ops_and_delete_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_actions, "_WORKSPACE", tmp_path)
    note = tmp_path / "notes.txt"
    note.write_text("Hello ECHO workspace", encoding="utf-8")

    assert "Hello ECHO workspace" in echo_actions.handle("c1", "Read file notes.txt", "", lambda *a: "")
    assert "Renamed notes.txt to summary.txt." in echo_actions.handle("c1", "Rename file notes.txt to summary.txt", "", lambda *a: "")
    assert not note.exists() and (tmp_path / "summary.txt").is_file()

    assert "Moved summary.txt to archive." in echo_actions.handle("c1", "Move file summary.txt to folder archive", "", lambda *a: "")
    assert (tmp_path / "archive" / "summary.txt").is_file()

    delete_msg = echo_actions.handle("c1", "Delete file summary.txt", "", lambda *a: "")
    assert "owner confirmation" in delete_msg.lower()
    assert (tmp_path / "archive" / "summary.txt").is_file()


def test_browser_tab_and_results_routing(monkeypatch):
    calls = []
    monkeypatch.setattr(echo_actions, "_browser_job", lambda action, query="", browser=None: calls.append((action, query)) or "ok")

    assert echo_actions.handle("c1", "List tabs", "", lambda *a: "") == "ok"
    assert echo_actions.handle("c1", "Next tab", "", lambda *a: "") == "ok"
    assert echo_actions.handle("c1", "Switch to tab 2", "", lambda *a: "") == "ok"
    assert echo_actions.handle("c1", "List YouTube results", "", lambda *a: "") == "ok"
    assert calls == [
        ("list_tabs", ""),
        ("switch_tab", "next"),
        ("switch_tab", "2"),
        ("list_results", ""),
    ]
