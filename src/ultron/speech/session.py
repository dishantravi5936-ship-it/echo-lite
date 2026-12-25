"""Authoritative active speech session manager and sentence chunker for ECHO Lite."""
from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field


_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…।])\s+")


def split_sentences(text: str, *, max_chunk_chars: int = 240) -> list[str]:
    """Split text into ordered, playable sentence chunks without losing punctuation."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return []
    raw_parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(cleaned) if p.strip()]
    chunks: list[str] = []
    for part in raw_parts:
        if len(part) <= max_chunk_chars:
            chunks.append(part)
            continue
        # Soft-split very long sentences on commas/semicolons/spaces.
        remaining = part
        while len(remaining) > max_chunk_chars:
            window = remaining[:max_chunk_chars]
            cut = max(window.rfind(", "), window.rfind("; "), window.rfind(" "))
            if cut < max_chunk_chars // 3:
                cut = max_chunk_chars
            chunks.append(remaining[:cut].strip())
            remaining = remaining[cut:].strip()
        if remaining:
            chunks.append(remaining)
    return chunks


@dataclass
class SpeechSession:
    session_id: int
    provider: str = ""
    text: str = ""
    started_at: float = field(default_factory=time.monotonic)
    cancel_event: threading.Event = field(default_factory=threading.Event)
    _abort_hooks: list[Callable[[], None]] = field(default_factory=list, repr=False)

    def add_abort_hook(self, fn: Callable[[], None]) -> None:
        if self.cancel_event.is_set():
            try:
                fn()
            except Exception:
                pass
            return
        self._abort_hooks.append(fn)

    def cancel(self) -> float:
        t0 = time.perf_counter()
        self.cancel_event.set()
        hooks, self._abort_hooks = list(self._abort_hooks), []
        for fn in hooks:
            try:
                fn()
            except Exception:
                pass
        return (time.perf_counter() - t0) * 1000

    @property
    def cancelled(self) -> bool:
        return self.cancel_event.is_set()


class SpeechSessionManager:
    """Single authoritative owner of the currently playing/synthesizing speech session."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._seq = 0
        self._active: SpeechSession | None = None

    def start(self, provider: str = "", text: str = "") -> SpeechSession:
        prev: SpeechSession | None
        with self._lock:
            prev = self._active
            self._seq += 1
            session = SpeechSession(session_id=self._seq, provider=provider, text=text[:200])
            self._active = session
        if prev is not None:
            prev.cancel()
        return session

    def cancel(self, session_id: int | None = None) -> tuple[bool, float]:
        t0 = time.perf_counter()
        target: SpeechSession | None = None
        with self._lock:
            if self._active is not None and (session_id is None or self._active.session_id == session_id):
                target = self._active
                self._active = None
        if target is None:
            return False, round((time.perf_counter() - t0) * 1000, 3)
        target.cancel()
        return True, round((time.perf_counter() - t0) * 1000, 3)

    def is_current(self, session_id: int) -> bool:
        with self._lock:
            return self._active is not None and self._active.session_id == session_id and not self._active.cancel_event.is_set()

    def finish(self, session_id: int) -> None:
        with self._lock:
            if self._active is not None and self._active.session_id == session_id:
                self._active = None

    def active_id(self) -> int:
        with self._lock:
            return self._active.session_id if self._active is not None else 0

    def status(self) -> dict:
        with self._lock:
            if self._active is None:
                return {"active": False, "session_id": 0, "provider": "", "cancelled": False}
            return {
                "active": True,
                "session_id": self._active.session_id,
                "provider": self._active.provider,
                "cancelled": self._active.cancelled,
            }


_DEFAULT_MANAGER = SpeechSessionManager()


def get_speech_manager() -> SpeechSessionManager:
    return _DEFAULT_MANAGER
