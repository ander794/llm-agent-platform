"""Shared data models for the platform.

The key idea here is the **RichResponse**: every agent returns a list of typed
"blocks" rather than a plain string. A block can be text, markdown, a table, or a
chart. The chat frontend knows how to render each block type, which is what lets
the platform answer with a chart or a data table instead of being limited to text.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

# --------------------------------------------------------------------------- #
# Rich content blocks (the agent -> UI contract)
# --------------------------------------------------------------------------- #


class TextBlock(BaseModel):
    type: Literal["text"] = "text"
    text: str


class MarkdownBlock(BaseModel):
    type: Literal["markdown"] = "markdown"
    markdown: str


class TableBlock(BaseModel):
    type: Literal["table"] = "table"
    title: Optional[str] = None
    columns: list[str]
    rows: list[list[Any]]


class ChartDataset(BaseModel):
    label: str
    data: list[float]


class ChartBlock(BaseModel):
    type: Literal["chart"] = "chart"
    chart_type: Literal["line", "bar", "pie", "doughnut"] = "line"
    title: Optional[str] = None
    labels: list[str]
    datasets: list[ChartDataset]


# A "Block" is any of the above. We keep it as a plain dict in transit so agents
# can build blocks ergonomically and FastAPI serialises them transparently.
Block = dict[str, Any]


# --------------------------------------------------------------------------- #
# Agent registration
# --------------------------------------------------------------------------- #


class AgentSpec(BaseModel):
    """Metadata a team provides when registering an agent.

    In a production system the `handler` would point at a remote endpoint or a
    deployed model. Here each registered agent is backed by a Python callable.
    """

    id: str
    name: str
    team: str
    description: str = Field(
        ..., description="What the agent does — used by the router to pick it."
    )
    capabilities: list[str] = Field(
        default_factory=list,
        description="Keywords/skills used for routing and offline fallback matching.",
    )
    example_queries: list[str] = Field(default_factory=list)
    output_types: list[str] = Field(
        default_factory=lambda: ["text"],
        description="Block types this agent can emit: text, markdown, table, chart.",
    )


# --------------------------------------------------------------------------- #
# Routing / orchestration
# --------------------------------------------------------------------------- #


class PlanStep(BaseModel):
    agent_id: str
    task: str = Field(..., description="The sub-task handed to this agent.")
    depends_on: list[int] = Field(
        default_factory=list,
        description="Indices of earlier steps whose output this step needs.",
    )


class RoutingPlan(BaseModel):
    reasoning: str
    workflow_type: Literal["single", "multi"] = "single"
    steps: list[PlanStep] = Field(default_factory=list)
    synthesize: bool = False
    routed_by: Literal["llm", "keyword-fallback"] = "llm"


class StepResult(BaseModel):
    agent_id: str
    agent_name: str
    team: str
    task: str
    summary: str
    blocks: list[Block] = Field(default_factory=list)


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = Field(
        default=None,
        description="Conversation id; omit on the first turn and reuse what's returned.",
    )


class ChatResponse(BaseModel):
    session_id: str
    plan: RoutingPlan
    steps: list[StepResult] = Field(default_factory=list)
    answer_blocks: list[Block] = Field(default_factory=list)
