"""Request router.

Given a user message and the agent registry, produce a `RoutingPlan`: which
agent(s) to invoke, in what order, with what sub-task, and whether to synthesise a
combined answer at the end.

Primary path: ask the LLM for a structured plan (constrained JSON). Fallback:
deterministic keyword scoring over each agent's capabilities, so routing works
with no API key.
"""
from __future__ import annotations

from .llm import llm
from .models import PlanStep, RoutingPlan
from .registry import AgentRegistry

_PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning": {"type": "string"},
        "workflow_type": {"type": "string", "enum": ["single", "multi"]},
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "agent_id": {"type": "string"},
                    "task": {"type": "string"},
                    "depends_on": {"type": "array", "items": {"type": "integer"}},
                },
                "required": ["agent_id", "task", "depends_on"],
                "additionalProperties": False,
            },
        },
        "synthesize": {"type": "boolean"},
    },
    "required": ["reasoning", "workflow_type", "steps", "synthesize"],
    "additionalProperties": False,
}


def _system_prompt(registry: AgentRegistry) -> str:
    return (
        "You are the routing brain of an LLM agent platform at a financial firm. "
        "Teams register specialised agents; your job is to map an incoming user request "
        "to the right agent(s) and produce an execution plan.\n\n"
        "Available agents:\n"
        f"{registry.catalog_text()}\n\n"
        "Rules:\n"
        "- Choose the smallest set of agents that fully answers the request.\n"
        "- Use a single step when one agent suffices (workflow_type='single').\n"
        "- Use multiple steps for compound requests (workflow_type='multi'). Example: "
        "'analyse my portfolio and its risk' -> portfolio-analytics-agent then "
        "risk-analytics-agent (depends_on the portfolio step).\n"
        "- 'task' is a clear, self-contained instruction for that agent.\n"
        "- 'depends_on' lists indices (0-based) of earlier steps whose output this step needs.\n"
        "- Set synthesize=true when 2+ agents run and a combined narrative answer adds value.\n"
        "- Only use agent ids that exist in the catalog above."
    )


def _keyword_plan(message: str, registry: AgentRegistry) -> RoutingPlan:
    """Deterministic fallback: score agents by capability keyword hits."""
    msg = message.lower()
    scored: list[tuple[int, str]] = []
    for spec in registry.specs():
        score = sum(1 for kw in spec.capabilities if kw.lower() in msg)
        # Light boost if the team/name is mentioned.
        if spec.team.lower() in msg or spec.name.lower() in msg:
            score += 1
        if score:
            scored.append((score, spec.id))

    scored.sort(reverse=True)
    if not scored:
        # Nothing matched — default to research for an open-ended answer.
        return RoutingPlan(
            reasoning="No capability keywords matched; defaulting to the research agent.",
            workflow_type="single",
            steps=[PlanStep(agent_id="research-agent", task=message, depends_on=[])],
            synthesize=False,
            routed_by="keyword-fallback",
        )

    top = [agent_id for _, agent_id in scored[:3]]
    steps = [PlanStep(agent_id=a, task=message, depends_on=[]) for a in top]
    # If risk is selected alongside portfolio, make risk depend on portfolio.
    if "risk-analytics-agent" in top and "portfolio-analytics-agent" in top:
        r = top.index("risk-analytics-agent")
        p = top.index("portfolio-analytics-agent")
        steps[r].depends_on = [p]
    return RoutingPlan(
        reasoning="Matched agents by capability keywords: " + ", ".join(top),
        workflow_type="multi" if len(top) > 1 else "single",
        steps=steps,
        synthesize=len(top) > 1,
        routed_by="keyword-fallback",
    )


def route(message: str, registry: AgentRegistry, transcript: str = "") -> RoutingPlan:
    def offline():
        return _keyword_plan(message, registry).model_dump()

    # Give the router recent conversation so it can resolve follow-ups
    # ("...and its risk?", "what about ETH?") against prior turns.
    user = message
    if transcript:
        user = (
            f"Conversation so far:\n{transcript}\n\n"
            f"Latest user request (route THIS, using the conversation for context): {message}"
        )

    raw = llm.complete_json(
        system=_system_prompt(registry),
        user=user,
        schema=_PLAN_SCHEMA,
        offline_fn=offline,
    )
    print(f"Router: raw plan from LLM: {raw}")
    try:
        plan = RoutingPlan(**raw)
        plan.routed_by = "keyword-fallback" if not llm.online else "llm"
    except Exception:
        plan = _keyword_plan(message, registry)

    # Validate agent ids; drop unknown steps and fall back if nothing valid remains.
    plan.steps = [s for s in plan.steps if registry.has(s.agent_id)]
    if not plan.steps:
        plan = _keyword_plan(message, registry)
    
    print(f"Router: final plan: {plan}")
    return plan
