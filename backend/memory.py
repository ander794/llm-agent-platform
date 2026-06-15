"""Conversational memory — multi-turn session history.

Turns the platform from single-shot Q&A into a stateful conversation: the router
can resolve follow-ups ("...and its risk?") against prior turns, and agents can
stay on topic.

This is an in-process store for the demo. In production this is the seam where
you'd plug in Redis / Postgres (per-user, encrypted, with retention policy) — the
interface stays the same.
"""
from __future__ import annotations

import threading
import time
import uuid


class ConversationMemory:
    def __init__(self, max_turns: int = 24) -> None:
        self._sessions: dict[str, list[dict]] = {}
        self._lock = threading.Lock()
        self.max_turns = max_turns

    def new_session(self) -> str:
        return uuid.uuid4().hex

    def append(self, session_id: str, role: str, content: str) -> None:
        with self._lock:
            turns = self._sessions.setdefault(session_id, [])
            turns.append({"role": role, "content": content, "ts": time.time()})
            # Keep only the most recent turns (cheap, bounded memory).
            if len(turns) > self.max_turns:
                del turns[: len(turns) - self.max_turns]

    def history(self, session_id: str, limit: int = 6) -> list[dict]:
        with self._lock:
            return list(self._sessions.get(session_id, []))[-limit:]

    def transcript(self, session_id: str, limit: int = 6) -> str:
        """Recent history rendered for prompting, oldest first."""
        turns = self.history(session_id, limit)
        if not turns:
            return ""
        label = {"user": "User", "assistant": "Assistant"}
        return "\n".join(f"{label.get(t['role'], t['role'])}: {t['content']}" for t in turns)


# Module-level singleton.
memory = ConversationMemory()
