"""Thin wrapper around the Anthropic SDK.

Two responsibilities:
  1. Provide `complete_json()` for structured routing decisions.
  2. Provide `complete_text()` for narrative generation (e.g. the research agent
     and the final synthesizer).

If `ANTHROPIC_API_KEY` is not set — or any API call fails — we fall back to a
deterministic offline behaviour so the demo always runs. Callers pass an
`offline_fn` describing what to do without a model.
"""
from __future__ import annotations

import json
import os
from typing import Any, Callable, Optional

try:
    import anthropic
except ImportError:  # pragma: no cover - anthropic is a hard dependency at runtime
    anthropic = None  # type: ignore

MODEL = os.environ.get("LLM_MODEL", "claude-opus-4-8")
EFFORT = os.environ.get("LLM_EFFORT", "medium")


class LLM:
    def __init__(self) -> None:
        self._client = None
        self.online = False
        key = os.environ.get("ANTHROPIC_API_KEY")
        if key and anthropic is not None:
            try:
                self._client = anthropic.Anthropic(api_key=key)
                self.online = True
            except Exception:  # pragma: no cover - defensive
                self._client = None
                self.online = False

    @property
    def mode(self) -> str:
        return "live" if self.online else "offline-mock"

    # ------------------------------------------------------------------ #

    def complete_json(
        self,
        *,
        system: str,
        user: str,
        schema: dict[str, Any],
        offline_fn: Callable[[], dict[str, Any]],
    ) -> dict[str, Any]:
        """Return a JSON object constrained to `schema`, or the offline result."""
        if not self.online:
            return offline_fn()
        try:
            resp = self._client.messages.create(  # type: ignore[union-attr]
                model=MODEL,
                max_tokens=2000,
                thinking={"type": "adaptive"},
                output_config={
                    "effort": EFFORT,
                    "format": {"type": "json_schema", "schema": schema},
                },
                system=system,
                messages=[{"role": "user", "content": user}],
            )
            text = next((b.text for b in resp.content if b.type == "text"), "{}")
            return json.loads(text)
        except Exception:
            # Any failure (network, rate limit, parse) degrades gracefully.
            return offline_fn()

    def complete_text(
        self,
        *,
        system: str,
        user: str,
        offline_text: str,
        max_tokens: int = 1200,
    ) -> str:
        if not self.online:
            return offline_text
        try:
            resp = self._client.messages.create(  # type: ignore[union-attr]
                model=MODEL,
                max_tokens=max_tokens,
                thinking={"type": "adaptive"},
                output_config={"effort": EFFORT},
                system=system,
                messages=[{"role": "user", "content": user}],
            )
            return next((b.text for b in resp.content if b.type == "text"), offline_text)
        except Exception:
            return offline_text


# Module-level singleton — created once at import.
llm = LLM()
