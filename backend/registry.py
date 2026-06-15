"""Agent registry.

Teams register an `AgentSpec` together with a `handler` callable. The registry is
the single source of truth that the router consults to decide where to send a
request, and that the orchestrator uses to actually invoke agents.
"""
from __future__ import annotations

from typing import Callable

from .agents.base import AgentContext
from .models import AgentSpec, Block

# A handler takes the sub-task string + context and returns (summary, blocks).
AgentHandler = Callable[[str, AgentContext], tuple[str, list[Block]]]


class AgentRegistry:
    def __init__(self) -> None:
        self._specs: dict[str, AgentSpec] = {}
        self._handlers: dict[str, AgentHandler] = {}

    def register(self, spec: AgentSpec, handler: AgentHandler) -> None:
        if spec.id in self._specs:
            raise ValueError(f"Agent '{spec.id}' is already registered")
        self._specs[spec.id] = spec
        self._handlers[spec.id] = handler

    def unregister(self, agent_id: str) -> None:
        self._specs.pop(agent_id, None)
        self._handlers.pop(agent_id, None)

    def has(self, agent_id: str) -> bool:
        return agent_id in self._specs

    def spec(self, agent_id: str) -> AgentSpec:
        return self._specs[agent_id]

    def handler(self, agent_id: str) -> AgentHandler:
        return self._handlers[agent_id]

    def specs(self) -> list[AgentSpec]:
        return list(self._specs.values())

    def catalog_text(self) -> str:
        """Human/LLM-readable catalog used in the router's system prompt."""
        lines = []
        for s in self._specs.values():
            caps = ", ".join(s.capabilities) or "—"
            outs = ", ".join(s.output_types)
            lines.append(
                f"- id: {s.id}\n"
                f"  name: {s.name} (team: {s.team})\n"
                f"  description: {s.description}\n"
                f"  capabilities: {caps}\n"
                f"  output_types: {outs}"
            )
        return "\n".join(lines)
