"""Example agents shipped with the platform.

Each module exposes a `SPEC` (AgentSpec) and a `run(task, context)` callable.
`build_default_registry()` wires them all into a registry.
"""
from __future__ import annotations

from ..registry import AgentRegistry
from . import compliance, knowledge, market_data, portfolio, research, risk

_MODULES = [market_data, portfolio, risk, research, knowledge, compliance]


def build_default_registry() -> AgentRegistry:
    registry = AgentRegistry()
    for module in _MODULES:
        registry.register(module.SPEC, module.run)
    return registry
