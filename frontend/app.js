// Chat frontend for the Agent Platform.
// Renders the routing plan, each agent step, and rich blocks (text/markdown/table/chart).

const messagesEl = document.getElementById("messages");
const form = document.getElementById("composer");
const input = document.getElementById("input");
const sendBtn = document.getElementById("send");
const statusEl = document.getElementById("status");
const agentListEl = document.getElementById("agent-list");
const suggestionsEl = document.getElementById("suggestions");

const SUGGESTIONS = [
  "What's the price of AAPL and NVDA?",
  "Show my portfolio allocation",
  "Analyse my portfolio and its risk",
  "Outlook for semiconductors?",
  "Can I buy 5,000 shares of NVDA? Check compliance.",
];

let chartSeq = 0;
let sessionId = null; // set from the first response, reused for follow-ups

// ---- bootstrap -------------------------------------------------------------
init();

async function init() {
  renderSuggestions();
  try {
    const health = await fetchJSON("/api/health");
    const live = health.llm_mode === "live";
    statusEl.innerHTML =
      `<span class="dot ${live ? "live" : "mock"}"></span>` +
      `Router: <strong>${live ? "live LLM" : "offline mock"}</strong> · ${health.model} · ${health.agents} agents`;
    const { agents } = await fetchJSON("/api/agents");
    renderAgents(agents);
  } catch (e) {
    statusEl.innerHTML = `<span class="dot mock"></span>Backend unreachable`;
  }
}

function renderSuggestions() {
  SUGGESTIONS.forEach((s) => {
    const b = document.createElement("button");
    b.className = "suggestion";
    b.textContent = s;
    b.onclick = () => {
      input.value = s;
      form.requestSubmit();
    };
    suggestionsEl.appendChild(b);
  });
}

function renderAgents(agents) {
  agentListEl.innerHTML = "";
  agents.forEach((a) => {
    const el = document.createElement("div");
    el.className = "agent";
    el.innerHTML =
      `<div class="name">${esc(a.name)}</div>` +
      `<div class="team">${esc(a.team)}</div>` +
      `<div class="desc">${esc(a.description)}</div>`;
    agentListEl.appendChild(el);
  });
}

// ---- chat submit -----------------------------------------------------------
form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text) return;

  clearWelcome();
  appendUser(text);
  input.value = "";
  setBusy(true);

  const thinking = appendThinking();
  try {
    const res = await fetchJSON("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: text, session_id: sessionId }),
    });
    sessionId = res.session_id; // keep the conversation going across turns
    thinking.remove();
    renderResponse(res);
  } catch (err) {
    thinking.remove();
    appendError(err.message || "Request failed");
  } finally {
    setBusy(false);
    input.focus();
  }
});

// ---- rendering -------------------------------------------------------------
function renderResponse(res) {
  const wrap = document.createElement("div");
  wrap.className = "msg assistant";

  wrap.appendChild(renderPlan(res.plan, res.steps));
  res.steps.forEach((step) => wrap.appendChild(renderStep(step)));
  if (res.answer_blocks && res.answer_blocks.length) {
    wrap.appendChild(renderAnswer(res.answer_blocks));
  }

  messagesEl.appendChild(wrap);
  scrollDown();
}

function renderPlan(plan, steps) {
  const el = document.createElement("div");
  el.className = "plan";
  // Show the flow in true execution order (dependencies first).
  const flow = (steps && steps.length ? steps : plan.steps)
    .map((s) => `<span class="node">${esc(s.agent_id)}</span>`)
    .join('<span class="arrow">→</span>');
  el.innerHTML =
    `<div class="plan-head">` +
    `<span class="badge ${plan.workflow_type}">${plan.workflow_type}-agent</span>` +
    `<span class="badge ${plan.routed_by}">${plan.routed_by}</span>` +
    `</div>` +
    `<div class="reasoning">${esc(plan.reasoning)}</div>` +
    `<div class="flow">${flow}</div>`;
  return el;
}

function renderStep(step) {
  const el = document.createElement("div");
  el.className = "step";
  el.innerHTML =
    `<div class="step-head">` +
    `<span class="agent-name">${esc(step.agent_name)}</span>` +
    `<span class="team-chip">${esc(step.team)}</span>` +
    `</div>` +
    `<div class="step-task">▸ ${esc(step.task)}</div>`;
  step.blocks.forEach((b) => el.appendChild(renderBlock(b)));
  return el;
}

function renderAnswer(blocks) {
  const el = document.createElement("div");
  el.className = "answer";
  el.innerHTML = `<div class="answer-label">Combined answer</div>`;
  blocks.forEach((b) => el.appendChild(renderBlock(b)));
  return el;
}

function renderBlock(block) {
  switch (block.type) {
    case "text":
      return div("block text", esc(block.text).replace(/\n/g, "<br>"));
    case "markdown":
      return div("block md", renderMarkdown(block.markdown));
    case "table":
      return renderTable(block);
    case "chart":
      return renderChart(block);
    default:
      return div("block text", esc(JSON.stringify(block)));
  }
}

function renderTable(block) {
  const wrap = document.createElement("div");
  wrap.className = "block";
  if (block.title) wrap.appendChild(div("table-title", esc(block.title)));
  const t = document.createElement("table");
  const head = "<tr>" + block.columns.map((c) => `<th>${esc(c)}</th>`).join("") + "</tr>";
  const body = block.rows
    .map((row) => {
      const cells = row
        .map((cell) => {
          const v = String(cell);
          const cls = ["PASS", "FAIL", "WARN"].includes(v) ? ` class="status-${v}"` : "";
          return `<td${cls}>${esc(v)}</td>`;
        })
        .join("");
      return `<tr>${cells}</tr>`;
    })
    .join("");
  t.innerHTML = `<thead>${head}</thead><tbody>${body}</tbody>`;
  wrap.appendChild(t);
  return wrap;
}

function renderChart(block) {
  const wrap = document.createElement("div");
  wrap.className = "block";
  const box = document.createElement("div");
  box.className = "chart-wrap";
  if (block.title) box.appendChild(div("chart-title", esc(block.title)));
  const canvasBox = document.createElement("div");
  canvasBox.className = "chart-canvas-box";
  const canvas = document.createElement("canvas");
  canvas.id = `chart-${chartSeq++}`;
  canvasBox.appendChild(canvas);
  box.appendChild(canvasBox);
  wrap.appendChild(box);

  // Chart.js needs the canvas in the DOM; defer construction a tick.
  setTimeout(() => buildChart(canvas, block), 0);
  return wrap;
}

const PALETTE = ["#4cc2ff", "#3fb950", "#d29922", "#f85149", "#a371f7", "#ff9bce", "#56d4dd"];

function buildChart(canvas, block) {
  const isCircular = block.chart_type === "pie" || block.chart_type === "doughnut";
  const datasets = block.datasets.map((ds, i) => {
    if (isCircular) {
      return {
        label: ds.label,
        data: ds.data,
        backgroundColor: block.labels.map((_, j) => PALETTE[j % PALETTE.length]),
        borderColor: "#161c24",
        borderWidth: 2,
      };
    }
    const color = PALETTE[i % PALETTE.length];
    return {
      label: ds.label,
      data: ds.data,
      backgroundColor: block.chart_type === "bar" ? color : color + "33",
      borderColor: color,
      borderWidth: 2,
      tension: 0.3,
      fill: block.chart_type === "line",
      pointRadius: 3,
    };
  });

  new Chart(canvas.getContext("2d"), {
    type: block.chart_type,
    data: { labels: block.labels, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: isCircular || block.datasets.length > 1,
          labels: { color: "#8b98a5", font: { size: 11 } },
        },
      },
      scales: isCircular
        ? {}
        : {
            x: { ticks: { color: "#8b98a5" }, grid: { color: "#2a3540" } },
            y: { ticks: { color: "#8b98a5" }, grid: { color: "#2a3540" } },
          },
    },
  });
}

// ---- tiny markdown (headings, lists, bold, code, blockquote) --------------
function renderMarkdown(md) {
  const lines = md.split("\n");
  let html = "";
  let inList = false;
  const closeList = () => { if (inList) { html += "</ul>"; inList = false; } };

  for (let raw of lines) {
    const line = raw.trimEnd();
    if (/^###\s+/.test(line)) { closeList(); html += `<h3>${inline(line.replace(/^###\s+/, ""))}</h3>`; }
    else if (/^##\s+/.test(line)) { closeList(); html += `<h2>${inline(line.replace(/^##\s+/, ""))}</h2>`; }
    else if (/^>\s?/.test(line)) { closeList(); html += `<blockquote>${inline(line.replace(/^>\s?/, ""))}</blockquote>`; }
    else if (/^[-*]\s+/.test(line)) { if (!inList) { html += "<ul>"; inList = true; } html += `<li>${inline(line.replace(/^[-*]\s+/, ""))}</li>`; }
    else if (line === "") { closeList(); }
    else { closeList(); html += `<p>${inline(line)}</p>`; }
  }
  closeList();
  return html;
}

function inline(s) {
  return esc(s)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`(.+?)`/g, "<code>$1</code>")
    .replace(/_(.+?)_/g, "<em>$1</em>");
}

// ---- helpers ---------------------------------------------------------------
function appendUser(text) {
  const el = document.createElement("div");
  el.className = "msg user";
  el.innerHTML = `<div class="bubble">${esc(text)}</div>`;
  messagesEl.appendChild(el);
  scrollDown();
}
function appendThinking() {
  const el = document.createElement("div");
  el.className = "msg assistant";
  el.innerHTML = `<div class="thinking">Routing to agents</div>`;
  messagesEl.appendChild(el);
  scrollDown();
  return el;
}
function appendError(msg) {
  const el = document.createElement("div");
  el.className = "msg assistant";
  el.innerHTML = `<div class="plan" style="border-color:var(--red)">⚠️ ${esc(msg)}</div>`;
  messagesEl.appendChild(el);
  scrollDown();
}
function clearWelcome() {
  const w = messagesEl.querySelector(".welcome");
  if (w) w.remove();
}
function setBusy(b) { sendBtn.disabled = b; input.disabled = b; }
function scrollDown() { messagesEl.scrollTop = messagesEl.scrollHeight; }
function div(cls, html) { const d = document.createElement("div"); d.className = cls; d.innerHTML = html; return d; }
function esc(s) {
  return String(s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
async function fetchJSON(url, opts) {
  const r = await fetch(url, opts);
  if (!r.ok) {
    let detail = r.statusText;
    try { detail = (await r.json()).detail || detail; } catch {}
    throw new Error(detail);
  }
  return r.json();
}
