"""Yahoo Finance chart API — free equities & indices, no API key.

One call returns both the latest price and the price history, e.g.:
  https://query1.finance.yahoo.com/v8/finance/chart/AAPL?range=6mo&interval=1d

Note: Yahoo rate-limits aggressively per source IP (HTTP 429). When that happens
`series()` returns None and the agent falls back to sample data. On a normal
network it works without a key.
"""
from __future__ import annotations

from .http import fetch_json

_HOSTS = ("query1", "query2")


def series(symbol: str, rng: str = "6mo", interval: str = "1d") -> dict | None:
    for host in _HOSTS:
        url = (
            f"https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}"
            f"?range={rng}&interval={interval}"
        )
        try:
            data = fetch_json(url)
        except Exception:
            continue

        result = (data or {}).get("chart", {}).get("result")
        if not result:
            continue
        r = result[0]
        meta = r.get("meta", {})
        timestamps = r.get("timestamp") or []
        quote = (r.get("indicators", {}).get("quote") or [{}])[0]
        closes_raw = quote.get("close") or []

        epochs: list[int] = []
        closes: list[float] = []
        for ts, c in zip(timestamps, closes_raw):
            if c is None:
                continue
            epochs.append(int(ts))
            closes.append(float(c))
        if not closes:
            continue

        return {
            "source": "yahoo",
            "symbol": meta.get("symbol", symbol),
            "name": meta.get("shortName") or meta.get("longName") or symbol,
            "currency": meta.get("currency", "USD"),
            "price": float(meta.get("regularMarketPrice") or closes[-1]),
            "epochs": epochs,
            "closes": closes,
        }
    return None
