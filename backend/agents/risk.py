"""Risk Analytics Agent — owned by the Risk team.

Computes portfolio risk from **real price history** (free, no-key sources):
annualised volatility, historical 1-day VaR (95/99%), beta vs the S&P 500, max
drawdown, and per-position risk contribution. Falls back to representative sample
metrics when live history is unavailable.

In a multi-agent workflow it runs after the Portfolio agent; it values the same
book so weights are consistent.
"""
from __future__ import annotations

from .. import analytics, datasources
from ..data import book
from ..models import AgentSpec
from .base import AgentContext, chart, table, text

SPEC = AgentSpec(
    id="risk-analytics-agent",
    name="Risk Analytics Agent",
    team="Risk",
    description=(
        "Computes portfolio risk metrics from live price history: annualised volatility, "
        "historical Value-at-Risk (VaR), beta to the benchmark, max drawdown and per-position "
        "risk contribution. Often runs after the Portfolio Analytics Agent."
    ),
    capabilities=["risk", "var", "value at risk", "volatility", "beta", "drawdown", "stress", "exposure"],
    example_queries=[
        "What's the risk on my portfolio?",
        "Compute 1-day 95% VaR",
        "How volatile is my book?",
    ],
    output_types=["table", "chart", "text"],
)

_BENCHMARK = "BTC"          # crypto book -> beta vs Bitcoin
_BENCHMARK_LABEL = "BTC"

# Fallback (used when live history is unavailable).
_FALLBACK_METRICS = [
    ("1-day VaR (95%)", "$96,400", "4.10% of NAV"),
    ("1-day VaR (99%)", "$148,200", "6.30% of NAV"),
    ("Annualised volatility", "58.2%", f"vs ~52% {_BENCHMARK_LABEL}"),
    ("Portfolio beta", "1.12", f"to {_BENCHMARK_LABEL}"),
    ("Max drawdown (period)", "-34.8%", "peak-to-trough"),
]
_FALLBACK_CONTRIB = [("NVDA", 31.0), ("AAPL", 22.0), ("MSFT", 17.0),
                     ("JPM", 11.0), ("XOM", 9.0), ("UNH", 7.0)]


def _compute_live(val: dict):
    """Return (metric_rows, contrib_pairs) from real history, or None if data missing."""
    weights = {r["ticker"]: r["weight"] / 100.0 for r in val["rows"]}
    nav = val["nav"]

    returns_by: dict[str, list[float]] = {}
    vol_by: dict[str, float] = {}
    for ticker, _sector, _shares, _cost in book.HOLDINGS:
        s = datasources.get_series(ticker)
        if not s or len(s["closes"]) < 30:
            return None
        rets = analytics.daily_returns(s["closes"])
        returns_by[ticker] = rets
        vol_by[ticker] = analytics.annualised_vol(rets)

    bench = datasources.get_series(_BENCHMARK)
    if not bench or len(bench["closes"]) < 30:
        return None
    bench_rets = analytics.daily_returns(bench["closes"])

    # Align all series to the shortest common length (from the most recent end).
    length = min([len(r) for r in returns_by.values()] + [len(bench_rets)])
    bench_rets = bench_rets[-length:]
    for t in returns_by:
        returns_by[t] = returns_by[t][-length:]

    # Weighted daily portfolio return series (cash contributes 0).
    port_rets = []
    for i in range(length):
        port_rets.append(sum(weights.get(t, 0.0) * returns_by[t][i] for t in returns_by))

    ann_vol = analytics.annualised_vol(port_rets) * 100.0
    var95 = -analytics.percentile(port_rets, 5) * nav
    var99 = -analytics.percentile(port_rets, 1) * nav
    b = analytics.beta(port_rets, bench_rets)
    mdd = analytics.max_drawdown(port_rets)
    bench_vol = analytics.annualised_vol(bench_rets) * 100.0

    metrics = [
        ("1-day VaR (95%)", f"${var95:,.0f}", f"{100 * var95 / nav:.2f}% of NAV"),
        ("1-day VaR (99%)", f"${var99:,.0f}", f"{100 * var99 / nav:.2f}% of NAV"),
        ("Annualised volatility", f"{ann_vol:.1f}%", f"vs {bench_vol:.1f}% {_BENCHMARK_LABEL}"),
        ("Portfolio beta", f"{b:.2f}", f"to {_BENCHMARK_LABEL}"),
        ("Max drawdown (period)", f"{mdd:.1f}%", "peak-to-trough"),
    ]

    # Risk contribution ~ weight x own volatility, normalised to 100%.
    raw = {t: weights.get(t, 0.0) * vol_by[t] for t in returns_by}
    total = sum(raw.values()) or 1.0
    contrib = sorted(((t, 100 * v / total) for t, v in raw.items()), key=lambda x: -x[1])
    return metrics, contrib


def run(task: str, context: AgentContext):
    val = book.valuation()
    live = _compute_live(val) if val["live"] else None

    if live:
        metrics, contrib = live
        provenance = "computed from live price history"
    else:
        metrics, contrib = _FALLBACK_METRICS, _FALLBACK_CONTRIB
        provenance = "representative sample metrics (live history unavailable)"

    var95 = metrics[0][1]
    vol = metrics[2][1]
    beta = metrics[3][1]
    summary = (
        f"Portfolio risk ({provenance}): 1-day 95% VaR {var95}, volatility {vol}, "
        f"beta {beta}; top risk from {contrib[0][0]}."
    )

    blocks = [text(summary)]
    if context.upstream:
        blocks.append(
            text("Risk computed on the holdings surfaced upstream:\n" + context.upstream_text())
        )
    blocks.append(
        table(["Metric", "Value", "Note"], [[m, v, n] for (m, v, n) in metrics],
              title=f"Risk metrics — {provenance}")
    )
    blocks.append(
        chart(
            "bar",
            [t for t, _ in contrib],
            [{"label": "Risk contribution %", "data": [round(v, 1) for _, v in contrib]}],
            title="Risk contribution by position",
        )
    )
    return summary, blocks
