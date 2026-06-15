"""CoinGecko — free crypto prices & history, no API key.

  https://api.coingecko.com/api/v3/coins/bitcoin/market_chart?vs_currency=usd&days=180
"""
from __future__ import annotations

from .http import fetch_json

# Common ticker -> CoinGecko id.
SYMBOL_TO_ID = {
    "BTC": "bitcoin",
    "ETH": "ethereum",
    "SOL": "solana",
    "XRP": "ripple",
    "ADA": "cardano",
    "DOGE": "dogecoin",
    "BNB": "binancecoin",
}


def series(symbol: str, days: int = 180) -> dict | None:
    coin_id = SYMBOL_TO_ID.get(symbol.upper())
    if not coin_id:
        return None
    url = (
        f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"
        f"?vs_currency=usd&days={days}"
    )
    try:
        data = fetch_json(url)
    except Exception:
        return None

    prices = (data or {}).get("prices") or []
    if not prices:
        return None
    epochs = [int(p[0] / 1000) for p in prices]
    closes = [float(p[1]) for p in prices]
    return {
        "source": "coingecko",
        "symbol": symbol.upper(),
        "name": coin_id.replace("-", " ").title(),
        "currency": "USD",
        "price": closes[-1],
        "epochs": epochs,
        "closes": closes,
    }
