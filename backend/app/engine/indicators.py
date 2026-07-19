"""Pure-Python technical indicators.

All functions accept / return plain Python lists of floats (or candle dicts) so
the engine has zero heavy numeric dependencies and runs anywhere.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple


def _closes(candles: Sequence[dict]) -> List[float]:
    return [c["c"] for c in candles]


def sma(values: Sequence[float], period: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(values)
    if period <= 0:
        return out
    running = 0.0
    for i, v in enumerate(values):
        running += v
        if i >= period:
            running -= values[i - period]
        if i >= period - 1:
            out[i] = running / period
    return out


def ema(values: Sequence[float], period: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(values)
    if period <= 0 or len(values) == 0:
        return out
    alpha = 2.0 / (period + 1)
    # Seed with SMA of first `period` values.
    seed = 0.0
    for i in range(min(period, len(values))):
        seed += values[i]
    if len(values) < period:
        return out
    prev = seed / period
    out[period - 1] = prev
    for i in range(period, len(values)):
        prev = values[i] * alpha + prev * (1 - alpha)
        out[i] = prev
    return out


def rma(values: Sequence[float], period: int) -> List[Optional[float]]:
    """Wilder's smoothing."""
    out: List[Optional[float]] = [None] * len(values)
    if len(values) < period or period <= 0:
        return out
    seed = sum(values[:period]) / period
    prev = seed
    out[period - 1] = prev
    for i in range(period, len(values)):
        prev = (prev * (period - 1) + values[i]) / period
        out[i] = prev
    return out


def true_ranges(candles: Sequence[dict]) -> List[float]:
    trs: List[float] = []
    for i, c in enumerate(candles):
        if i == 0:
            trs.append(c["h"] - c["l"])
        else:
            pc = candles[i - 1]["c"]
            trs.append(max(c["h"] - c["l"], abs(c["h"] - pc), abs(c["l"] - pc)))
    return trs


def atr(candles: Sequence[dict], period: int = 14) -> List[Optional[float]]:
    return rma(true_ranges(candles), period)


def rsi(closes: Sequence[float], period: int = 14) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(closes)
    if len(closes) < period + 1:
        return out
    gains = 0.0
    losses = 0.0
    for i in range(1, period + 1):
        ch = closes[i] - closes[i - 1]
        if ch >= 0:
            gains += ch
        else:
            losses -= ch
    avg_g = gains / period
    avg_l = losses / period
    out[period] = 100.0 if avg_l == 0 else 100.0 - 100.0 / (1 + avg_g / avg_l)
    for i in range(period + 1, len(closes)):
        ch = closes[i] - closes[i - 1]
        g = ch if ch >= 0 else 0.0
        l = -ch if ch < 0 else 0.0
        avg_g = (avg_g * (period - 1) + g) / period
        avg_l = (avg_l * (period - 1) + l) / period
        out[i] = 100.0 if avg_l == 0 else 100.0 - 100.0 / (1 + avg_g / avg_l)
    return out


def rolling_std(values: Sequence[float], period: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(values)
    for i in range(period - 1, len(values)):
        window = values[i - period + 1 : i + 1]
        mean = sum(window) / period
        var = sum((x - mean) ** 2 for x in window) / period
        out[i] = var ** 0.5
    return out


def session_vwap(candles: Sequence[dict]) -> float:
    """Cumulative session VWAP from the start of `candles`."""
    pv = 0.0
    vol = 0.0
    for c in candles:
        typical = (c["h"] + c["l"] + c["c"]) / 3.0
        pv += typical * c["v"]
        vol += c["v"]
    return (pv / vol) if vol > 0 else (candles[-1]["c"] if candles else 0.0)


def session_vwap_series(candles: Sequence[dict]) -> List[float]:
    pv = 0.0
    vol = 0.0
    out: List[float] = []
    for c in candles:
        typical = (c["h"] + c["l"] + c["c"]) / 3.0
        pv += typical * c["v"]
        vol += c["v"]
        out.append(pv / vol if vol > 0 else c["c"])
    return out


def session_vwap_bands(
    candles: Sequence[dict],
) -> Tuple[float, float, float, float, float]:
    """Return (vwap, std, band+1σ, band-1σ, band+2σ, band-2σ)."""
    vwap = session_vwap(candles)
    typical = [(c["h"] + c["l"] + c["c"]) / 3.0 for c in candles]
    vol = sum(c["v"] for c in candles) or 1.0
    var = sum(c["v"] * (tp - vwap) ** 2 for c, tp in zip(candles, typical)) / vol
    std = var ** 0.5
    return vwap, std, vwap + std, vwap - std, vwap + 2 * std, vwap - 2 * std


def rvol(volumes: Sequence[float], lookback: int = 20) -> float:
    """Current bar's volume relative to the average of prior `lookback` bars."""
    if not volumes:
        return 1.0
    cur = volumes[-1]
    hist = volumes[-(lookback + 1) : -1]
    if not hist:
        return 1.0
    avg = sum(hist) / len(hist)
    return (cur / avg) if avg > 0 else 1.0


def avg_volume(volumes: Sequence[float], lookback: int = 20) -> float:
    hist = volumes[-(lookback + 1) : -1] if len(volumes) > 1 else volumes
    return sum(hist) / len(hist) if hist else 0.0


def zscore(value: float, values: Sequence[float], period: int = 20) -> float:
    window = values[-period:] if len(values) >= period else list(values)
    if not window:
        return 0.0
    mean = sum(window) / len(window)
    var = sum((x - mean) ** 2 for x in window) / len(window)
    sd = var ** 0.5
    return (value - mean) / sd if sd > 0 else 0.0


def quantile(values: Sequence[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = max(0, min(len(s) - 1, int(q * (len(s) - 1))))
    return s[idx]


def pivot_swings(
    candles: Sequence[dict], n: int = 2
) -> Tuple[List[dict], List[dict]]:
    """Fractal pivot detection.

    A bar is a swing high if its high is strictly greater than the N bars on
    each side; a swing low if its low is strictly lower than the N bars on each
    side. Returns (swing_highs, swing_lows) each as dicts with index/price.
    """
    highs: List[dict] = []
    lows: List[dict] = []
    for i in range(n, len(candles) - n):
        is_high = all(
            candles[i]["h"] > candles[j]["h"]
            for j in range(i - n, i + n + 1)
            if j != i
        )
        is_low = all(
            candles[i]["l"] < candles[j]["l"]
            for j in range(i - n, i + n + 1)
            if j != i
        )
        if is_high:
            highs.append({"i": i, "price": candles[i]["h"], "t": candles[i].get("t")})
        if is_low:
            lows.append({"i": i, "price": candles[i]["l"], "t": candles[i].get("t")})
    return highs, lows
