"""Knowledge Agent — owned by the Knowledge / Research Library team.

Retrieval-Augmented Generation over the firm's internal knowledge base (house
views, risk policy, product docs, compliance manuals). It retrieves the most
relevant document chunks, then answers **grounded only in those chunks**, with a
citations table — so every claim is traceable to a source (essential in finance).

Distinct from the Research agent: Research is open-ended market commentary;
Knowledge answers from the firm's own documents and policies.
"""
from __future__ import annotations

from ..knowledge import store
from ..llm import llm
from ..models import AgentSpec
from .base import AgentContext, markdown, table, text

SPEC = AgentSpec(
    id="knowledge-agent",
    name="Knowledge Base Agent",
    team="Knowledge / Research Library",
    description=(
        "Answers questions from the firm's internal knowledge base — house views, risk "
        "policies, product/mandate docs, compliance and onboarding procedures — using "
        "retrieval-augmented generation with source citations. Use for 'what is our policy/"
        "view/limit/procedure on X' questions."
    ),
    capabilities=[
        "policy", "knowledge", "document", "house view", "guidance", "procedure",
        "limit", "mandate", "restricted", "suitability", "kyc", "what is our", "firm",
    ],
    example_queries=[
        "What's our house view on digital assets?",
        "What are our position and concentration limits?",
        "Is the Growth mandate suitable for capital preservation?",
    ],
    output_types=["markdown", "table", "text"],
)

_SYSTEM = (
    "You are the firm's knowledge-base assistant. Answer the question using ONLY the "
    "provided document excerpts. Cite the source document title in square brackets after "
    "each claim, e.g. [Risk Policy — Position & Concentration Limits]. If the excerpts do "
    "not contain the answer, say so plainly — do not use outside knowledge or invent figures. "
    "Be concise and use Markdown."
)


def _format_context(hits) -> str:
    parts = []
    for c, score in hits:
        parts.append(f"[{c['title']}] (relevance {score:.2f})\n{c['text']}")
    return "\n\n".join(parts)


def run(task: str, context: AgentContext):
    query = f"{task} {context.user_message}".strip()
    hits = store.search(query, k=4)

    if not hits:
        msg = "No relevant documents were found in the firm knowledge base for that question."
        return msg, [text(msg)]

    grounding = _format_context(hits)
    offline = (
        "**From the firm knowledge base:**\n\n"
        + "\n\n".join(f"- _{c['title']}_: {c['text']}" for c, _ in hits)
        + "\n\n> Offline mode: showing the retrieved passages directly. "
        "Set `ANTHROPIC_API_KEY` for a synthesised, cited answer."
    )
    user = (
        f"Question: {context.user_message}\nSub-task: {task}\n\n"
        f"Document excerpts:\n{grounding}\n\nAnswer with citations."
    )
    answer = llm.complete_text(system=_SYSTEM, user=user, offline_text=offline, max_tokens=900)

    # Citations table — provenance for every retrieved source.
    seen: set[str] = set()
    cite_rows = []
    for c, score in hits:
        if c["doc_id"] in seen:
            continue
        seen.add(c["doc_id"])
        snippet = c["text"][:90].replace("\n", " ") + ("…" if len(c["text"]) > 90 else "")
        cite_rows.append([c["title"], c["category"], snippet, f"{score:.2f}"])

    summary = f"Answered from {len(cite_rows)} firm document(s): " + ", ".join(
        r[0] for r in cite_rows
    )
    blocks = [
        markdown(answer),
        table(["Source", "Category", "Snippet", "Relevance"], cite_rows, title="Citations"),
    ]
    return summary, blocks
