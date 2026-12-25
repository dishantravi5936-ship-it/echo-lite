"""T1-1 60-utterance IntentRouter eval (B1-1) + T1-3 fault-injection verifier tests."""
from __future__ import annotations

import statistics

from ultron.server import echo_tools
from ultron.server.router import IntentRouter

# 30 commands x 2 phrasings = 60 utterances
EVAL_60: list[tuple[str, str]] = [
    ("what is the time", "get_time"),
    ("tell me the time", "get_time"),
    ("what is the date", "get_date"),
    ("what day is it", "get_date"),
    ("what can you do", "capabilities"),
    ("who are you", "capabilities"),
    ("system status", "system_status"),
    ("check system status", "system_status"),
    ("switch to offline mode", "set_mode"),
    ("enable hybrid mode", "set_mode"),
    ("stop listening", "set_mic"),
    ("turn off microphone", "set_mic"),
    ("start listening", "set_mic"),
    ("turn on the microphone", "set_mic"),
    ("be quiet", "set_dnd"),
    ("enable do not disturb", "set_dnd"),
    ("disable do not disturb", "set_dnd"),
    ("exit quiet mode", "set_dnd"),
    ("mute voice", "set_speaking"),
    ("disable speaking", "set_speaking"),
    ("unmute voice", "set_speaking"),
    ("enable speaking", "set_speaking"),
    ("open notepad", "open_app"),
    ("launch calculator", "open_app"),
    ("switch to chrome", "focus_window"),
    ("focus edge window", "focus_window"),
    ("open chrome and search youtube for machine learning courses", "browser_search"),
    ("open edge and search google for cuda optimization", "browser_search"),
    ("search youtube for python tutorials", "browser_search"),
    ("search google for fastapi docs in chrome", "browser_search"),
    ("open youtube in chrome", "open_url"),
    ("visit https://github.com in edge", "open_url"),
    ("play the first youtube video", "youtube_play"),
    ("play second result", "youtube_play"),
    ("pause the youtube video", "youtube_pause"),
    ("pause playback", "youtube_pause"),
    ("resume the youtube video", "youtube_resume"),
    ("resume playback", "youtube_resume"),
    ("list tabs", "list_tabs"),
    ("which tabs are open", "list_tabs"),
    ("next tab", "switch_tab"),
    ("switch to tab 2", "switch_tab"),
    ("new tab in chrome", "new_tab"),
    ("open a new browser tab", "new_tab"),
    ("list youtube results", "list_results"),
    ("read search results", "list_results"),
    ("create folder demo", "create_folder"),
    ("create a test folder named notes", "create_folder"),
    ("read file hello.txt", "read_file"),
    ("read the file summary.md", "read_file"),
    ("rename file old.txt to new.txt", "rename_file"),
    ("move file notes.txt to folder archive", "move_file"),
    ("find file report", "find_file"),
    ("what is on my screen", "observe_window"),
    ("read this window", "observe_window"),
    ("12 plus 30", "arithmetic"),
    ("what is 9 times 7", "arithmetic"),
    ("remind me to stretch in 10 minutes", "set_reminder"),
    ("remember that I prefer dark mode", "remember"),
    ("set volume to 40%", "volume"),
]


def test_b1_1_sixty_utterance_eval():
    assert len(EVAL_60) == 60
    router = IntentRouter()
    hits = 0
    latencies = []
    misses = []
    for text, expected in EVAL_60:
        decision = router.route(text)
        latencies.append(decision.latency_ms)
        actual = decision.tool_call.name if decision.tool_call else None
        if actual == expected and decision.llm_calls == 0 and decision.layer in {"layer1", "layer2"}:
            hits += 1
        else:
            misses.append((text, expected, actual, decision.layer, decision.reason_code))
    accuracy = hits / len(EVAL_60)
    p50 = statistics.median(latencies)
    assert accuracy >= 0.95, f"accuracy={accuracy:.2%}, misses={misses}"
    assert p50 < 5.0, f"Layer-1 p50 latency too high: {p50:.3f} ms"


def test_open_ended_routes_to_llm_with_reason_code():
    router = IntentRouter()
    decision = router.route("Explain why gradient descent converges on convex functions")
    assert decision.layer == "llm"
    assert decision.tool_call is None
    assert decision.reason_code == "no_deterministic_match"


def test_t1_3_fault_injection_verifiers(tmp_path, monkeypatch):
    monkeypatch.setattr(echo_tools, "_WORKSPACE", tmp_path)

    # Reading nonexistent file must fail honestly (no silent success).
    r_missing = echo_tools.execute("read_file", {"filename": "ghost.txt"})
    assert not r_missing.ok and not r_missing.verified and r_missing.verification_detail == "not_found"

    # Renaming missing file must fail honestly.
    r_ren_missing = echo_tools.execute("rename_file", {"src": "ghost.txt", "dst": "other.txt"})
    assert not r_ren_missing.ok and not r_ren_missing.verified and r_ren_missing.verification_detail == "src_missing"

    # Overwriting existing destination must be refused.
    (tmp_path / "a.txt").write_text("alpha", encoding="utf-8")
    (tmp_path / "b.txt").write_text("beta", encoding="utf-8")
    r_collision = echo_tools.execute("rename_file", {"src": "a.txt", "dst": "b.txt"})
    assert not r_collision.ok and not r_collision.verified and r_collision.verification_detail == "dst_exists"

    # Secret-like file content must be blocked.
    (tmp_path / "secret.txt").write_text("OPENAI_API_KEY=sk-1234567890abcdefghijklmnop", encoding="utf-8")
    r_secret = echo_tools.execute("read_file", {"filename": "secret.txt"})
    assert not r_secret.ok and r_secret.verification_detail == "secret_blocked"

    # Non-text extension rejected.
    (tmp_path / "bin.exe").write_bytes(b"MZ")
    r_ext = echo_tools.execute("read_file", {"filename": "bin.exe"})
    assert not r_ext.ok and r_ext.verification_detail == "unsupported_suffix"
