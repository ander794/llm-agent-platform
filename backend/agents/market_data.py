"""Market Data Agent — owned by the Market Data team.

Live quotes + price-history chart from free, no-key sources (Yahoo Finance for
equities/indices, CoinGecko for crypto). Falls back to a small built-in sample
universe when a source is unreachable or rate-limited.
"""
from __future__ import annotations

import re

from .. import datasources
from ..models import AgentSpec
from .base import AgentContext, chart, table, text

SPEC = AgentSpec(
    id="market-data-agent",
    name="Market Data Agent",
    team="Market Data",
    description=(
        "Provides live and historical market data: real-time quotes and price history "
        "for equities, indices and crypto. Powered by free public data sources."
    ),
    capabilities=["quote", "price", "ticker", "stock", "crypto", "market", "history", "chart", "index"],
    example_queries=[
        "What's the price of AAPL?",
        "Show me a 6-month price chart for MSFT",
        "Quote me BTC and ETH",
    ],
    output_types=["table", "chart", "text"],
)

# Offline fallback universe (last close + synthetic 6-point monthly history).
_FALLBACK = {
    "AAPL": {"name": "Apple Inc.", "last": 212.4, "ccy": "USD",
             "history": [185.2, 191.0, 198.7, 205.1, 209.9, 212.4]},
    "MSFT": {"name": "Microsoft Corp.", "last": 432.1, "ccy": "USD",
             "history": [398.0, 405.5, 412.2, 420.0, 428.3, 432.1]},
    "NVDA": {"name": "NVIDIA Corp.", "last": 124.7, "ccy": "USD",
             "history": [88.4, 95.0, 103.6, 110.2, 119.5, 124.7]},
    "BTC": {"name": "Bitcoin", "last": 66690.0, "ccy": "USD",
            "history": [42000, 51000, 58000, 61000, 64000, 66690]},
    "ETH": {"name": "Ethereum", "last": 1828.6, "ccy": "USD",
            "history": [2200, 2050, 1950, 1900, 1860, 1829]},
}
_FALLBACK_MONTHS = ["M-5", "M-4", "M-3", "M-2", "M-1", "Now"]

# Symbols we recognise in free text: equities + known crypto tickers.
_KNOWN = ["AAPL", "MSFT", "NVDA", "AMZN", "TSLA", "JPM", "XOM", "UNH", "GOOGL", "META"] + list(
    datasources.CRYPTO.keys()
)


def _symbols_in(message: str) -> list[str]:
    found = [t for t in _KNOWN if re.search(rf"\b{t}\b", message, re.IGNORECASE)]
    # de-dup, preserve order
    seen, out = set(), []
    for t in found:
        if t.upper() not in seen:
            seen.add(t.upper())
            out.append(t.upper())
    return out or ["AAPL", "MSFT", "NVDA"]


def run(task: str, context: AgentContext):
    symbols = _symbols_in(f"{task} {context.user_message}")

    quote_rows = []
    datasets = []
    chart_labels: list[str] = []
    live_sources: set[str] = set()
    any_fallback = False

    for sym in symbols:
        s = datasources.get_series(sym)
        if s:
            labels, values = datasources.downsample(s["epochs"], s["closes"], n=6)
            if not chart_labels:
                chart_labels = labels
            quote_rows.append([sym, s["name"], f"{s['price']:,.2f}", s["currency"]])
            datasets.append({"label": sym, "data": values})
            live_sources.add(s["source"])
        else:
            any_fallback = True
            fb = _FALLBACK.get(sym, _FALLBACK["AAPL"])
            if not chart_labels:
                chart_labels = _FALLBACK_MONTHS
            quote_rows.append([sym, fb["name"], f"{fb['last']:,.2f}", fb["ccy"]])
            datasets.append({"label": sym, "data": fb["history"]})

    if live_sources and not any_fallback:
        provenance = "live · " + ", ".join(sorted(live_sources))
    elif live_sources:
        provenance = "partly live (" + ", ".join(sorted(live_sources)) + "), rest sample"
    else:
        provenance = "sample data (live sources unreachable)"

    summary = f"Quotes and price history for {', '.join(symbols)} ({provenance})."
    blocks = [
        text(summary),
        table(["Symbol", "Name", "Last", "Ccy"], quote_rows, title=f"Latest quotes — {provenance}"),
        chart("line", chart_labels, datasets, title="Price history"),
    ]
    return summary, blocks
