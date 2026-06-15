# LLM Agent Platform for a Financial Firm

A platform where internal teams **register their AI agents**, and a single **chat
interface** routes each incoming request to the right agent(s). Simple requests go
to one agent; compound requests trigger a **multi-agent workflow** where agents run
in dependency order and their results are synthesised into one answer.

Agents reply with **rich content** — not just text, but **tables** and **charts**
too — so the desk can ask for a price history chart, a holdings table, or a
compliance checklist and get the appropriate visual back.

> Ships with **6 example agents** (Market Data, Portfolio, Risk, Research,
> Knowledge, Compliance), **multi-turn conversational memory**, and a **RAG
> knowledge base** grounded in firm documents with citations. Three of the data
> agents pull **real, live market data from free public APIs
> that need no key** (Yahoo Finance for equities/indices, CoinGecko for crypto) and
> degrade gracefully to sample data when a source is unreachable. Runs **with no
> keys at all** in offline mode; add an `ANTHROPIC_API_KEY` to switch the router and
> synthesiser to a live Claude model.

---

## Table of contents

- [What it does](#what-it-does)
- [Architecture](#architecture)
- [Request flow (diagram)](#request-flow)
- [Multi-agent workflow (diagram)](#multi-agent-workflow)
- [The agent contract](#the-agent-contract-rich-responses)
- [Example agents](#example-agents)
- [Live market data (free, no key)](#live-market-data-free-no-key)
- [Memory & RAG knowledge base](#memory--rag-knowledge-base)
- [Routing: LLM + offline fallback](#routing)
- [Quick start](#quick-start)
- [HTTP API](#http-api)
- [Registering a new agent](#registering-a-new-agent)
- [Project layout](#project-layout)
- [Design notes & extension points](#design-notes--extension-points)

---

## What it does

1. A user types a request into the chat UI.
2. The **Router** inspects the request against the **Agent Registry** and produces a
   **plan**: which agent(s) to call, in what order, with what sub-task.
3. The **Orchestrator** executes the plan, feeding each agent's output to any
   downstream agent that depends on it.
4. Each agent returns **typed content blocks** (text / markdown / table / chart).
5. If multiple agents ran, a **Synthesiser** writes a combined narrative answer.
6. The UI renders the plan trace, every agent's blocks, and the combined answer.

---

## Architecture

```mermaid
flowchart LR
    subgraph Client
        UI["Chat UI<br/>(HTML + JS + Chart.js)"]
    end

    subgraph Backend["FastAPI backend"]
        API["/api/chat<br/>gateway/"]
        ROUTER["Router<br/>(LLM or keyword)"]
        ORCH["Orchestrator<br/>(workflow engine)"]
        REG[("Agent Registry")]
        SYNTH["Synthesiser"]
        LLM["LLM wrapper<br/>(Anthropic SDK)"]
    end

    subgraph Agents["Registered agents (per team)"]
        A1["Market Data"]
        A2["Portfolio"]
        A3["Risk"]
        A4["Research"]
        A5["Compliance"]
    end

    subgraph Free["Free public APIs (no key)"]
        Y["Yahoo Finance<br/>equities/indices"]
        CG["CoinGecko<br/>crypto"]
    end

    UI -->|POST message| API
    API --> ROUTER
    ROUTER -->|reads catalog| REG
    ROUTER -->|plan| ORCH
    ORCH -->|invoke| REG
    REG --> A1 & A2 & A3 & A4 & A5
    A1 & A2 & A3 -. live data .-> Y & CG
    ORCH --> SYNTH
    ROUTER -. structured plan .-> LLM
    SYNTH -. narrative .-> LLM
    A4 -. narrative .-> LLM
    ORCH -->|rich blocks| API
    API -->|plan + blocks| UI
```

**Separation of concerns:**

| Component | File | Responsibility |
|-----------|------|----------------|
| Registry | `backend/registry.py` | Source of truth for registered agents (specs + handlers) |
| Router | `backend/router.py` | Maps a request to a plan (LLM structured output, with keyword fallback) |
| Orchestrator | `backend/orchestrator.py` | Runs the plan in dependency order; runs the synthesiser |
| LLM wrapper | `backend/llm.py` | Anthropic calls with a graceful offline mock |
| Agents | `backend/agents/*.py` | Each team's agent: a `SPEC` + a `run()` handler |
| Gateway | `backend/main.py` | FastAPI endpoints + serves the frontend |
| Frontend | `frontend/*` | Chat UI; renders text, tables, charts |

---

## Request flow

What happens for a single request, end to end:

```mermaid
sequenceDiagram
    actor User
    participant UI as Chat UI
    participant API as /api/chat
    participant R as Router
    participant O as Orchestrator
    participant Ag as Agent(s)
    participant S as Synthesiser

    User->>UI: "Analyse my portfolio and its risk"
    UI->>API: POST {message}
    API->>R: route(message, registry)
    R-->>API: RoutingPlan {steps, depends_on, synthesize}
    API->>O: execute(plan)
    O->>Ag: run(task, context)  (in dependency order)
    Ag-->>O: (summary, blocks[])
    O->>S: synthesize(results)  (if multi-agent)
    S-->>O: combined answer (markdown)
    O-->>API: steps[] + answer_blocks[]
    API-->>UI: ChatResponse
    UI-->>User: plan trace + tables + charts + answer
```

---

## Multi-agent workflow

The orchestrator supports workflows where one agent's output feeds the next. A step
declares `depends_on` (indices of earlier steps), and the orchestrator topologically
orders execution and threads upstream summaries into the dependent agent's context.

Example — *"Analyse my portfolio and its risk, then check NVDA for compliance"*:

```mermaid
flowchart TD
    START([User request]) --> P["Portfolio Analytics Agent<br/>holdings + allocation chart"]
    P -->|holdings context| RK["Risk Analytics Agent<br/>VaR, volatility, risk chart"]
    START --> C["Compliance Agent<br/>pre-trade checklist"]
    P --> SYN["Synthesiser<br/>combined answer"]
    RK --> SYN
    C --> SYN
    SYN --> OUT([Rendered in chat])
```

Risk runs **after** Portfolio (it depends on it); Compliance runs independently;
the Synthesiser ties all three together.

---

## The agent contract (rich responses)

Every agent returns a list of **typed blocks**. The frontend has a renderer per
type — this is what lets an agent answer with a chart or table instead of text.

| Block | Shape | Rendered as |
|-------|-------|-------------|
| `text` | `{type, text}` | A paragraph |
| `markdown` | `{type, markdown}` | Headings, lists, bold, blockquotes |
| `table` | `{type, title?, columns[], rows[][]}` | An HTML table (status cells auto-coloured) |
| `chart` | `{type, chart_type, title?, labels[], datasets[]}` | A Chart.js `line` / `bar` / `pie` / `doughnut` |

A handler is just:

```python
def run(task: str, context: AgentContext) -> tuple[str, list[Block]]:
    ...
    return summary, blocks   # summary feeds downstream agents + the synthesiser
```

`AgentContext` carries the original `user_message` and `upstream` (the summaries of
any agents this one depended on), so an agent can react to what ran before it.

---

## Example agents

| Agent | Team | Data source | Answers with | Example query |
|-------|------|-------------|--------------|---------------|
| **Market Data** | Market Data | **live** (Yahoo / CoinGecko) | quotes table + price-history line chart | *"Quote me BTC and ETH"* |
| **Portfolio Analytics** | Portfolio Mgmt | **live** prices on a sample book | holdings table + allocation doughnut | *"Show my portfolio allocation"* |
| **Risk Analytics** | Risk | **live** price history | risk-metrics table + risk-contribution bar chart | *"What's the risk on my portfolio?"* |
| **Investment Research** | Research | LLM (or canned offline) | narrative markdown briefing | *"Outlook for semiconductors?"* |
| **Knowledge Base** | Knowledge / Research Library | **RAG over firm docs** | cited answer + citations table | *"What are our position limits?"* |
| **Compliance & Controls** | Compliance | internal rules | pass/fail pre-trade checklist table | *"Can I buy 5,000 NVDA? Check compliance."* |

The three data agents call free public APIs and fall back to sample data on any
failure. Research is LLM-backed; Compliance encodes firm-internal rules. See
[Live market data](#live-market-data-free-no-key) below.

---

## Live market data (free, no key)

The three data agents fetch from free public APIs through a small facade
([`backend/datasources/`](backend/datasources/)). **No API keys, no accounts.**

| Source | Used for | Endpoint (no key) |
|--------|----------|-------------------|
| **Yahoo Finance** | equities & indices (price + history) | `query1.finance.yahoo.com/v8/finance/chart/{SYMBOL}` |
| **CoinGecko** | crypto (price + history) | `api.coingecko.com/api/v3/coins/{id}/market_chart` |

How it's wired:

- `datasources.get_series(symbol)` returns a normalised `{price, closes[], …}` for
  any equity or crypto symbol, or `None` on failure. Responses are TTL-cached
  (5 min) so repeated queries don't hammer the providers. Implemented with the
  Python **standard library only** (`urllib`) — no extra dependencies.
- **Market Data** charts live price history; **Portfolio** values a sample book of
  unit quantities at live prices; **Risk** computes volatility, historical VaR,
  beta vs the benchmark and max drawdown from real daily returns
  (`backend/analytics.py`).
- The sample book ([`backend/data/book.py`](backend/data/book.py)) holds **crypto
  assets** (BTC/ETH/SOL/BNB/XRP/DOGE) so Portfolio and Risk are **reliably live with
  no key from any IP** (CoinGecko isn't IP-throttled), with **beta measured vs BTC**.
  The exact same code values an equity book — swap the holdings and benchmark back to
  tickers + `^GSPC` once you have a non-rate-limited equity feed.
- **Graceful fallback:** any network error, rate limit, or unknown symbol falls
  back to built-in sample data, and the response is tagged `live · <source>`,
  `partly live`, or `sample data` so it's always clear what you're looking at.

> **Heads-up on rate limits:** Yahoo Finance rate-limits per source IP (HTTP 429).
> From a shared/cloud IP equity calls may fall back to sample data; on a normal
> network they return live data. CoinGecko (crypto) is not IP-throttled the same
> way, so crypto queries like *"quote BTC and ETH"* are reliably live.
>
> Swapping in a keyed provider (Alpha Vantage, Finnhub, Polygon, Twelve Data) is a
> drop-in: add a module under `datasources/` and read the key from the environment.

---

## Memory & RAG knowledge base

Two kinds of memory turn the platform from single-shot Q&A into a stateful brain.

**Conversational memory** ([`backend/memory.py`](backend/memory.py)) — each request
carries a `session_id`; the server keeps recent turns and feeds the transcript to
the router, so **follow-ups resolve against prior turns**. Ask *"show my portfolio
allocation"* then just *"and what about its risk?"* — the router sends the second
(which never says "portfolio") to the Risk agent, reasoning explicitly about *"the
portfolio shown previously."* In-memory for the demo; the same interface is where
you'd plug Redis/Postgres (per-user, encrypted, retention policy).

**Semantic memory / RAG** ([`backend/knowledge/`](backend/knowledge/)) — the
**Knowledge agent** answers from the firm's own documents (house views, risk
policy, mandates, compliance manuals). It uses a small, **dependency-free TF-IDF
retriever** (`knowledge/store.py`) to fetch the most relevant chunks, then answers
**grounded only in those chunks**, with **inline citations** and a citations table.
If the documents don't contain the answer, it says so rather than hallucinating —
essential in finance. The `search(query, k) -> [(chunk, score)]` interface is
exactly what you'd keep when swapping in a real vector DB with embeddings.

```bash
curl -s -X POST http://127.0.0.1:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"what are our position and concentration limits?"}'
# -> Knowledge agent: cited answer + Citations table (Source / Category / Snippet / Relevance)
```

---

## Routing

The router asks the LLM for a **structured plan** (JSON constrained to a schema)
using the registry's agent catalog as context:

```jsonc
{
  "reasoning": "...",
  "workflow_type": "multi",
  "steps": [
    {"agent_id": "portfolio-analytics-agent", "task": "...", "depends_on": []},
    {"agent_id": "risk-analytics-agent",      "task": "...", "depends_on": [0]}
  ],
  "synthesize": true
}
```

If no `ANTHROPIC_API_KEY` is set, or any LLM call fails, the router falls back to
**deterministic keyword scoring** over each agent's `capabilities`. Unknown agent
ids are filtered out, and an empty plan falls back to the research agent. The chat
UI shows whether a request was `llm`-routed or `keyword-fallback`.

Model: `claude-opus-4-8` with adaptive thinking (configurable via `LLM_MODEL` /
`LLM_EFFORT`).

---

## Quick start

```bash
cd llm-agent-platform
./run.sh                 # creates venv, installs deps, starts the server
# → open http://127.0.0.1:8000
```

Or manually:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # optionally add ANTHROPIC_API_KEY
uvicorn backend.main:app --reload --port 8000
```

**Offline by default** (deterministic router + canned research text). To enable
live LLM routing and synthesis, set `ANTHROPIC_API_KEY` in `.env`. The header in
the UI shows `live LLM` vs `offline mock`.

---

## HTTP API

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/health` | Status + whether the LLM is live or mocked |
| `GET` | `/api/agents` | The registered agent catalog |
| `POST` | `/api/agents` | Register a new agent (metadata) at runtime |
| `DELETE` | `/api/agents/{id}` | Unregister an agent |
| `POST` | `/api/chat` | Route + orchestrate; returns plan + rich blocks |

`POST /api/chat` example:

```bash
curl -s -X POST http://127.0.0.1:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"Analyse my portfolio and its risk"}'
```

Returns `{ plan, steps[], answer_blocks[] }` — `steps` are in execution order, each
carrying its agent's content blocks.

---

## Registering a new agent

**At runtime (metadata only)** — registers a spec backed by a stub handler:

```bash
curl -s -X POST http://127.0.0.1:8000/api/agents \
  -H 'Content-Type: application/json' \
  -d '{
        "id": "fx-agent",
        "name": "FX Agent",
        "team": "FX Desk",
        "description": "Provides FX spot and forward rates.",
        "capabilities": ["fx", "currency", "exchange rate", "forward"],
        "output_types": ["table", "text"]
      }'
```

**In code (with a real handler)** — add `backend/agents/fx.py` exposing `SPEC` and
`run(task, context)`, then add the module to `_MODULES` in
`backend/agents/__init__.py`. That's all the router needs to start routing to it.

---

## Project layout

```
llm-agent-platform/
├── README.md
├── requirements.txt
├── run.sh                  # venv + install + launch
├── .env.example
├── backend/
│   ├── main.py             # FastAPI app: /api/* + static frontend
│   ├── models.py           # Pydantic models (RichResponse blocks, plan, etc.)
│   ├── registry.py         # Agent registry
│   ├── router.py           # LLM router + keyword fallback
│   ├── orchestrator.py     # Workflow engine + synthesiser
│   ├── llm.py              # Anthropic wrapper with offline mock
│   ├── analytics.py        # Risk math (vol, VaR, beta, drawdown) — stdlib only
│   ├── memory.py           # Conversational memory (multi-turn sessions)
│   ├── datasources/        # Free, no-key market data (facade + providers)
│   │   ├── __init__.py     # get_series() facade + symbol classification
│   │   ├── http.py         # urllib JSON fetch + TTL cache + downsample
│   │   ├── yahoo.py        # equities & indices
│   │   └── coingecko.py    # crypto
│   ├── knowledge/          # Semantic memory / RAG
│   │   ├── __init__.py     # store singleton
│   │   ├── corpus.py       # sample firm documents
│   │   └── store.py        # TF-IDF retriever (search)
│   ├── data/
│   │   └── book.py         # sample client book + live valuation()
│   └── agents/
│       ├── __init__.py     # build_default_registry()
│       ├── base.py         # AgentContext (+ transcript) + block builders
│       ├── market_data.py  # live quotes + history (Yahoo / CoinGecko)
│       ├── portfolio.py    # live valuation of the sample book
│       ├── risk.py         # real risk metrics from price history
│       ├── research.py
│       ├── knowledge.py    # RAG over firm docs with citations
│       └── compliance.py
└── frontend/
    ├── index.html
    ├── styles.css
    └── app.js              # chat UI + block renderers (Chart.js)
```

---

## Design notes & extension points

- **Why a registry + router split?** Teams own their agents independently; the
  router only needs each agent's `description` + `capabilities` to decide routing.
  Adding an agent never touches the router.
- **Why typed blocks?** It decouples agents from presentation. An agent declares
  *what* it produced (a table, a chart); the frontend owns *how* to draw it.
- **Graceful degradation** is deliberate: every LLM call has an offline path, so a
  missing key or a transient API error never takes the platform down — it just
  drops to deterministic routing and canned narratives.
- **Production hardening to add next:** authentication & per-team RBAC, remote
  agent handlers (HTTP/gRPC instead of in-process callables), streaming responses,
  request/response audit logging (important for a financial firm), persistent
  registry storage, and rate limiting. Routing decisions and the agent catalog are
  good prompt-cache candidates once on a live model.
- **Not financial advice.** The example agents emit general, illustrative data only.
```
