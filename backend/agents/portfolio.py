"""Portfolio Analytics Agent — owned by the Portfolio Management team.

Values the firm's sample 'Growth' book (share quantities + cost basis) against
**live prices** and returns a holdings table + sector allocation doughnut. Falls
back to per-name reference prices when live data is unavailable.
"""
from __future__ import annotations

from ..data import book
from ..models import AgentSpec
from .base import AgentContext, chart, table, text

SPEC = AgentSpec(
    id="portfolio-analytics-agent",
    name="Portfolio Analytics Agent",
    team="Portfolio Management",
    description=(
        "Analyses client portfolios: current holdings, weights, sector allocation, "
        "live market value and unrealised P&L (priced with live market data)."
    ),
    capabilities=["portfolio", "holdings", "allocation", "weights", "positions", "pnl", "exposure", "nav"],
    example_queries=[
        "Show me the allocation of the Growth portfolio",
        "What are my biggest positions?",
        "Break down my portfolio by sector",
    ],
    output_types=["table", "chart", "text"],
)


def run(task: str, context: AgentContext):
    val = book.valuation()
    rows_data = val["rows"]
    nav = val["nav"]
    provenance = "live prices" if val["live"] else "reference prices (live unavailable)"

    rows = []
    for r in rows_data:
        price = f"${r['price']:,.2f}" if r["price"] is not None else "—"
        rows.append(
            [
                r["ticker"],
                r["sector"],
                price,
                f"${r['market_value']:,.0f}",
                f"{r['weight']:.1f}%",
                f"{r['pnl_pct']:+.1f}%",
            ]
        )

    by_sector: dict[str, float] = {}
    for r in rows_data:
        by_sector[r["sector"]] = by_sector.get(r["sector"], 0.0) + r["weight"]

    top_class, top_weight = max(by_sector.items(), key=lambda kv: kv[1])
    summary = (
        f"'Digital Assets' portfolio: NAV ${nav:,.0f} across {len(book.HOLDINGS)} positions + cash, "
        f"largest class {top_class} ({top_weight:.0f}% of book). Priced with {provenance}."
    )
    blocks = [
        text(summary),
        table(
            ["Ticker", "Class", "Price", "Market Value", "Weight", "Unrealised P&L"],
            rows,
            title=f"Holdings — {provenance}",
        ),
        chart(
            "doughnut",
            list(by_sector.keys()),
            [{"label": "Weight %", "data": [round(v, 1) for v in by_sector.values()]}],
            title="Allocation by sector",
        ),
    ]
    return summary, blocks
