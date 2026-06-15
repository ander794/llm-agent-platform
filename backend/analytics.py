"""Small statistics helpers for the Risk agent — stdlib only, no numpy."""
from __future__ import annotations

import math


def daily_returns(closes: list[float]) -> list[float]:
    return [closes[i] / closes[i - 1] - 1.0 for i in range(1, len(closes)) if closes[i - 1]]


def mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def stdev(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def annualised_vol(returns: list[float]) -> float:
    return stdev(returns) * math.sqrt(252)


def covariance(a: list[float], b: list[float]) -> float:
    n = min(len(a), len(b))
    if n < 2:
        return 0.0
    a, b = a[-n:], b[-n:]
    ma, mb = mean(a), mean(b)
    return sum((a[i] - ma) * (b[i] - mb) for i in range(n)) / (n - 1)


def beta(portfolio: list[float], benchmark: list[float]) -> float:
    var_b = covariance(benchmark, benchmark)
    return covariance(portfolio, benchmark) / var_b if var_b else 0.0


def percentile(xs: list[float], p: float) -> float:
    """Linear-interpolated percentile (p in 0..100)."""
    if not xs:
        return 0.0
    s = sorted(xs)
    k = (len(s) - 1) * p / 100.0
    lo = math.floor(k)
    hi = math.ceil(k)
    if lo == hi:
        return s[int(k)]
    return s[lo] * (hi - k) + s[hi] * (k - lo)


def max_drawdown(returns: list[float]) -> float:
    """Worst peak-to-trough decline (%) over the compounded return path."""
    level = 1.0
    peak = 1.0
    worst = 0.0
    for r in returns:
        level *= 1.0 + r
        peak = max(peak, level)
        worst = min(worst, level / peak - 1.0)
    return worst * 100.0
