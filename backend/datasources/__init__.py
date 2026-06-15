"""Real, free, no-API-key market data sources.

Facade over multiple providers:
  - Yahoo Finance chart API  -> equities & indices (free, no key)
  - CoinGecko                -> crypto (free, no key)

Everything degrades gracefully: a network error, rate limit, or unknown symbol
returns ``None`` and the calling agent falls back to its built-in sample data, so
the platform never breaks when offline.
"""
from __future__ import annotations

from . import coingecko, yahoo
from .http import downsample

# Symbols CoinGecko knows about; everything else is treated as an equity/index.
CRYPTO = coingecko.SYMBOL_TO_ID


def classify(symbol: str) -> str:
    return "crypto" if symbol.upper() in CRYPTO else "equity"


def get_series(symbol: str) -> dict | None:
    """Normalised price series for a symbol, or None.

    Shape: {source, symbol, name, currency, price, epochs[], closes[]}
    """
    if classify(symbol) == "crypto":
        return coingecko.series(symbol)
    return yahoo.series(symbol)


__all__ = ["CRYPTO", "classify", "get_series", "downsample"]
