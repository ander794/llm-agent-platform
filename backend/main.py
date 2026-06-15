"""FastAPI application: the chat gateway + agent registry API.

Endpoints:
  GET  /api/health          -> status + whether the LLM is live or mocked
  GET  /api/agents          -> the registered agent catalog
  POST /api/agents          -> register a new agent at runtime (metadata only;
                               backed by a generic echo handler for demo purposes)
  DELETE /api/agents/{id}   -> unregister
  POST /api/chat            -> route + orchestrate, returns rich blocks

The frontend (static files) is served at '/'.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # read .env before constructing the LLM client

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from .agents import build_default_registry  # noqa: E402
from .agents.base import AgentContext  # noqa: E402
from .llm import llm  # noqa: E402
from .memory import memory  # noqa: E402
from .models import AgentSpec, ChatRequest, ChatResponse  # noqa: E402
from . import orchestrator, router  # noqa: E402

app = FastAPI(title="LLM Agent Platform", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

registry = build_default_registry()


def _generic_handler(task: str, context: AgentContext):
    """Fallback handler for agents registered at runtime via the API."""
    summary = f"(stub) received task: {task}"
    return summary, [{"type": "text", "text": summary}]


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "llm_mode": llm.mode,
        "model": os.environ.get("LLM_MODEL", "claude-opus-4-8"),
        "agents": len(registry.specs()),
    }


@app.get("/api/agents")
def list_agents():
    return {"agents": [s.model_dump() for s in registry.specs()]}


@app.post("/api/agents")
def register_agent(spec: AgentSpec):
    if registry.has(spec.id):
        raise HTTPException(status_code=409, detail=f"Agent '{spec.id}' already exists")
    registry.register(spec, _generic_handler)
    return {"registered": spec.id}


@app.delete("/api/agents/{agent_id}")
def unregister_agent(agent_id: str):
    if not registry.has(agent_id):
        raise HTTPException(status_code=404, detail=f"Agent '{agent_id}' not found")
    registry.unregister(agent_id)
    return {"unregistered": agent_id}


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    message = req.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="message must not be empty")

    # Resolve (or start) the conversation; use prior turns for follow-up routing.
    session_id = req.session_id or memory.new_session()
    transcript = memory.transcript(session_id)

    plan = router.route(message, registry, transcript)
    steps, answer_blocks = orchestrator.execute(plan, message, registry, transcript)

    # Persist this turn so the next request has context.
    assistant_summary = "; ".join(s.summary for s in steps) or "(no answer)"
    memory.append(session_id, "user", message)
    memory.append(session_id, "assistant", assistant_summary)

    return ChatResponse(
        session_id=session_id, plan=plan, steps=steps, answer_blocks=answer_blocks
    )


# --- static frontend (mounted last so /api/* takes precedence) --------------- #
_frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if _frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(_frontend_dir), html=True), name="frontend")
