"""Research Agent — owned by the Investment Research team.

Produces a narrative research briefing. This is the agent that genuinely benefits
from the LLM: when a key is configured it writes a tailored note; offline it
returns a structured canned briefing so the demo still reads sensibly.
"""
from __future__ import annotations

from ..llm import llm
from ..models import AgentSpec
from .base import AgentContext, markdown

SPEC = AgentSpec(
    id="research-agent",
    name="Investment Research Agent",
    team="Investment Research",
    description=(
        "Generates qualitative investment research and market commentary: company and "
        "sector outlooks, thesis summaries, narrative explanations of market moves. "
        "Use for open-ended 'why / explain / outlook' questions."
    ),
    capabilities=["research", "outlook", "thesis", "why", "explain", "analysis", "commentary", "view"],
    example_queries=[
        "What's the outlook for semiconductors?",
        "Explain why tech rallied this quarter",
        "Give me a research note on NVDA",
    ],
    output_types=["markdown", "text"],
)

_SYSTEM = (
    "You are a sell-side investment research analyst at a financial firm. Write a concise, "
    "well-structured research briefing in Markdown with short sections and bullet points. "
    "Be balanced, note key risks, and end with a one-line 'Stance'. Do not give personalised "
    "financial advice; this is general commentary."
)

_OFFLINE = """## Research Briefing (offline sample)

**Theme:** AI-driven demand continues to anchor the technology and semiconductor complex.

### Key points
- **Demand:** Data-centre and accelerator demand remains the dominant earnings driver; hyperscaler capex guidance is still rising.
- **Margins:** Pricing power is intact at the high end, though component costs and supply normalisation bear watching.
- **Breadth:** Leadership is narrow — a handful of mega-caps carry index returns, which raises concentration risk.

### Risks
- Multiple compression if rate-cut expectations unwind.
- Regulatory / export-control headlines.
- Any crack in the AI capex narrative.

**Stance:** Constructive but selective — favour quality balance sheets and durable demand.

> _This is a deterministic offline sample. Set `ANTHROPIC_API_KEY` to get a briefing tailored to your question._
"""


def run(task: str, context: AgentContext):
    upstream = context.upstream_text()
    user = (
        (f"Conversation so far:\n{context.transcript}\n\n" if context.transcript else "")
        + f"Client question: {context.user_message}\n"
        f"Specific sub-task for you: {task}\n"
        + (f"\nContext from other agents:\n{upstream}\n" if upstream else "")
        + "\nWrite the briefing now."
    )
    note = llm.complete_text(system=_SYSTEM, user=user, offline_text=_OFFLINE, max_tokens=1400)
    summary = "Investment research briefing prepared."
    return summary, [markdown(note)]
