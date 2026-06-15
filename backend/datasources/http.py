"""Tiny HTTP/JSON helper with a TTL cache — stdlib only, no extra dependencies."""
from __future__ import annotations

import json
import time
import urllib.request
from datetime import datetime, timezone
from typing import Any

_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)

# url -> (expires_at, value)
_CACHE: dict[str, tuple[float, Any]] = {}


def fetch_json(url: str, timeout: float = 8.0, ttl: float = 300.0) -> Any:
    """GET a JSON document, cached for `ttl` seconds. Raises on failure."""
    now = time.time()
    hit = _CACHE.get(url)
    if hit and hit[0] > now:
        return hit[1]

    req = urllib.request.Request(
        url, headers={"User-Agent": _UA, "Accept": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (trusted hosts)
        data = json.loads(resp.read().decode("utf-8"))

    _CACHE[url] = (now + ttl, data)
    return data


def downsample(epochs: list[int], closes: list[float], n: int = 6) -> tuple[list[str], list[float]]:
    """Reduce a daily series to ~n evenly spaced points with date labels."""
    if not closes:
        return [], []
    if len(closes) <= n:
        idx = list(range(len(closes)))
    else:
        step = (len(closes) - 1) / (n - 1)
        idx = [round(i * step) for i in range(n)]
    labels = [datetime.fromtimestamp(epochs[i], tz=timezone.utc).strftime("%b %d") for i in idx]
    values = [round(closes[i], 2) for i in idx]
    return labels, values
