"""The sample 'Digital Assets' client portfolio (crypto).

Holdings are stored as **unit quantities + cost basis** (the firm-internal facts);
market values, weights and P&L are computed against **live prices** from CoinGecko
via the datasources facade, with a fallback price per name so it still works
offline.

Both the Portfolio and Risk agents value the book through `valuation()`, so they
always agree on weights and NAV. (Crypto is used here because it is reliably live
from any IP with no API key; the same code values an equity book unchanged.)
"""
from __future__ import annotations

from .. import datasources

# ticker, asset class, units, average cost basis (per unit, USD)
HOLDINGS = [
    ("BTC", "Layer 1", 12, 35_000.00),
    ("ETH", "Smart Contract", 180, 1_700.00),
    ("SOL", "Layer 1", 1_500, 95.00),
    ("BNB", "Exchange", 300, 280.00),
    ("XRP", "Payments", 90_000, 0.50),
    ("DOGE", "Meme", 800_000, 0.08),
]
CASH = 200_000.0  # USD / stablecoin

# Used when live prices are unavailable, so valuation still returns sensible numbers.
FALLBACK_PRICE = {
    "BTC": 66_000.00,
    "ETH": 1_820.00,
    "SOL": 150.00,
    "BNB": 600.00,
    "XRP": 0.52,
    "DOGE": 0.12,
}


def valuation() -> dict:
    """Value the book at live prices (falling back per name).

    Returns {rows, nav, live} where each row has ticker, sector (asset class),
    shares (units), price, cost, market_value, pnl_pct, weight; and `live` is True
    only if every priced holding used a live quote.
    """
    rows = []
    live = True
    nav = CASH

    for ticker, asset_class, units, cost in HOLDINGS:
        s = datasources.get_series(ticker)
        if s:
            price = s["price"]
        else:
            price = FALLBACK_PRICE[ticker]
            live = False
        mv = units * price
        nav += mv
        rows.append(
            {
                "ticker": ticker,
                "sector": asset_class,
                "shares": units,
                "price": price,
                "cost": cost,
                "market_value": mv,
                "pnl_pct": (price / cost - 1.0) * 100.0,
            }
        )

    rows.append(
        {
            "ticker": "USD Cash",
            "sector": "Cash",
            "shares": None,
            "price": None,
            "cost": None,
            "market_value": CASH,
            "pnl_pct": 0.0,
        }
    )
    for r in rows:
        r["weight"] = 100.0 * r["market_value"] / nav if nav else 0.0

    return {"rows": rows, "nav": nav, "live": live}
