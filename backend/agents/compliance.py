"""Compliance Agent — owned by the Compliance team.

Runs a query or proposed trade through a set of pre-trade compliance rules and
returns a pass/fail checklist as a table. Demonstrates a control-style agent that
often runs as a gate at the end of a workflow.
"""
from __future__ import annotations

from ..models import AgentSpec
from .base import AgentContext, table, text

SPEC = AgentSpec(
    id="compliance-agent",
    name="Compliance & Controls Agent",
    team="Compliance",
    description=(
        "Checks requests and proposed trades against firm compliance rules: restricted "
        "list, position limits, concentration limits, suitability and disclosure. Returns "
        "a pass/fail checklist. Use as a control/gate step."
    ),
    capabilities=["compliance", "rule", "restricted", "limit", "approve", "trade", "control", "suitability"],
    example_queries=[
        "Can I buy 5,000 shares of NVDA?",
        "Is TSLA on the restricted list?",
        "Check this trade for compliance",
    ],
    output_types=["table", "text"],
)

# Sample rule set. Each check returns (rule, status, detail).
_RESTRICTED = {"XOM"}  # pretend Energy name is restricted this week


def _checks(message: str) -> list[tuple[str, str, str]]:
    upper = message.upper()
    restricted_hit = next((t for t in _RESTRICTED if t in upper), None)
    return [
        (
            "Restricted list",
            "FAIL" if restricted_hit else "PASS",
            f"{restricted_hit} is restricted" if restricted_hit else "No restricted names detected",
        ),
        ("Single-name concentration limit (25%)", "PASS", "Largest position 24.0% (AAPL)"),
        ("Sector concentration limit (60%)", "WARN", "Technology at 57% — approaching limit"),
        ("Position size vs ADV (10%)", "PASS", "Order < 3% of average daily volume"),
        ("Suitability / mandate", "PASS", "Consistent with 'Growth' mandate risk profile"),
        ("Disclosure required", "PASS", "No material non-public information flags"),
    ]


def run(task: str, context: AgentContext):
    checks = _checks(f"{task} {context.user_message}")
    rows = [[rule, status, detail] for (rule, status, detail) in checks]

    fails = [c for c in checks if c[1] == "FAIL"]
    warns = [c for c in checks if c[1] == "WARN"]
    if fails:
        verdict = f"❌ Blocked — {len(fails)} rule(s) failed."
    elif warns:
        verdict = f"⚠️ Conditional — {len(warns)} warning(s) to review before proceeding."
    else:
        verdict = "✅ Cleared — all compliance checks passed."

    blocks = [
        text(verdict),
        table(["Rule", "Status", "Detail"], rows, title="Pre-trade compliance checklist"),
    ]
    return verdict, blocks
