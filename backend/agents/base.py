"""Helpers shared by example agents.

`AgentContext` carries the original user message plus the outputs of any upstream
steps, so a downstream agent in a multi-agent workflow can react to what came
before it. Block builders keep agent code terse and consistent.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentContext:
    user_message: str
    # Outputs of upstream steps this agent depends on: list of {agent, summary}.
    upstream: list[dict[str, Any]] = field(default_factory=list)
    # Recent conversation transcript (oldest first), for follow-up awareness.
    transcript: str = ""

    def upstream_text(self) -> str:
        if not self.upstream:
            return ""
        return "\n".join(f"- {u['agent']}: {u['summary']}" for u in self.upstream)


def text(s: str) -> dict[str, Any]:
    return {"type": "text", "text": s}


def markdown(s: str) -> dict[str, Any]:
    return {"type": "markdown", "markdown": s}


def table(columns: list[str], rows: list[list[Any]], title: str | None = None) -> dict[str, Any]:
    return {"type": "table", "title": title, "columns": columns, "rows": rows}


def chart(
    chart_type: str,
    labels: list[str],
    datasets: list[dict[str, Any]],
    title: str | None = None,
) -> dict[str, Any]:
    return {
        "type": "chart",
        "chart_type": chart_type,
        "title": title,
        "labels": labels,
        "datasets": datasets,
    }
