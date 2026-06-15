"""Orchestrator.

Executes a `RoutingPlan` against the registry. Handles:
  - dependency ordering (a step runs after the steps it depends on),
  - threading upstream summaries into dependent agents' context,
  - an optional synthesis step that composes the per-agent outputs into a single
    narrative answer.
"""
from __future__ import annotations

from .agents.base import AgentContext
from .llm import llm
from .models import RoutingPlan, StepResult
from .registry import AgentRegistry


def _ordered_indices(plan: RoutingPlan) -> list[int]:
    """Return step indices in an order that respects depends_on (simple topo sort)."""
    n = len(plan.steps)
    done: set[int] = set()
    order: list[int] = []
    # Iterate until all scheduled; guard against cycles / bad indices.
    guard = 0
    while len(order) < n and guard <= n:
        for i, step in enumerate(plan.steps):
            if i in done:
                continue
            deps = [d for d in step.depends_on if 0 <= d < n]
            if all(d in done for d in deps):
                order.append(i)
                done.add(i)
        guard += 1
    # Append any stragglers (cyclic deps) in declaration order.
    order.extend(i for i in range(n) if i not in done)
    return order


def execute(
    plan: RoutingPlan,
    message: str,
    registry: AgentRegistry,
    transcript: str = "",
) -> tuple[list[StepResult], list[dict]]:
    results: dict[int, StepResult] = {}
    exec_order = _ordered_indices(plan)

    for i in exec_order:
        step = plan.steps[i]
        spec = registry.spec(step.agent_id)
        handler = registry.handler(step.agent_id)

        upstream = [
            {"agent": results[d].agent_name, "summary": results[d].summary}
            for d in step.depends_on
            if d in results
        ]
        ctx = AgentContext(user_message=message, upstream=upstream, transcript=transcript)

        try:
            summary, blocks = handler(step.task, ctx)
        except Exception as exc:  # an agent failing shouldn't crash the workflow
            summary = f"Agent '{spec.name}' failed: {exc}"
            blocks = [{"type": "text", "text": summary}]

        results[i] = StepResult(
            agent_id=spec.id,
            agent_name=spec.name,
            team=spec.team,
            task=step.task,
            summary=summary,
            blocks=blocks,
        )

    # Present steps in the order they actually ran (dependencies first).
    ordered_results = [results[i] for i in exec_order if i in results]
    answer_blocks = _synthesize(plan, message, ordered_results)
    return ordered_results, answer_blocks


_SYNTH_SYSTEM = (
    "You are the lead assistant of a financial firm's agent platform. Several specialist "
    "agents have each produced a partial answer. Write a short, cohesive Markdown summary "
    "that ties their findings together and directly answers the user's question. Reference "
    "the agents by name where helpful. Do not invent numbers beyond what the agents provided. "
    "Note this is general information, not personalised financial advice."
)


def _synthesize(plan: RoutingPlan, message: str, results: list[StepResult]) -> list[dict]:
    if not plan.synthesize or len(results) < 2:
        return []

    findings = "\n".join(f"- {r.agent_name} ({r.team}): {r.summary}" for r in results)
    offline = (
        "## Combined answer\n\n"
        f"Your request was handled by {len(results)} agents:\n\n{findings}\n\n"
        "See each agent's tables and charts above for detail."
    )
    user = f"User question: {message}\n\nAgent findings:\n{findings}\n\nWrite the combined summary."
    note = llm.complete_text(system=_SYNTH_SYSTEM, user=user, offline_text=offline, max_tokens=900)
    return [{"type": "markdown", "markdown": note}]
