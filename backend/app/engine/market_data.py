"""Synthetic OHLCV market-data generator.

Produces realistic, deterministic (seeded) candles across timeframes so the
app has a live-looking feed, a backtest harness, and reproducible self-tests —
no external exchange connection required. A real provider can be swapped in
later by implementing the same `build_mtf` interface.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional

TF_MIN = {"5m": 5, "15m": 15, "1h": 60, "4h": 240}

REGIMES = {
    "uptrend": {"drift": 0.0009, "sigma": 0.0042, "label": "Bull Trend"},
    "downtrend": {"drift": -0.0009, "sigma": 0.0042, "label": "Bear Trend"},
    "range": {"drift": 0.0, "sigma": 0.0030, "label": "Range"},
    "volatile": {"drift": 0.0002, "sigma": 0.011, "label": "High Volatility"},
    "choppy": {"drift": 0.0, "sigma": 0.006, "label": "Choppy / Mean-Reversion"},
}


def regime_from_symbol(symbol: str) -> str:
    h = abs(hash(symbol)) % 5
    return list(REGIMES.keys())[h]


def _base_5m(
    count: int,
    regime: str,
    seed: int,
    start_price: float,
    start_ms: int,
) -> List[dict]:
    cfg = REGIMES.get(regime, REGIMES["range"])
    rnd = random.Random(seed)
    price = start_price
    now = start_ms
    candles: List[dict] = []
    vol_base = max(50.0, start_price * 800.0)
    for i in range(count):
        # Occasionally inject an impulse candle (helps order-block detection).
        impulse = rnd.random() < 0.02
        drift = cfg["drift"] * (1.0 if not impulse else 6.0)
        sigma = cfg["sigma"] * (1.0 if not impulse else 2.2)
        ret = drift + sigma * rnd.gauss(0, 1)
        o = price
        c = max(0.0001, o * (1 + ret))
        wick = abs(rnd.gauss(0, 1)) * sigma * 0.6
        hi = max(o, c) * (1 + wick)
        lo = min(o, c) * (1 - wick)
        move = abs(ret) / (sigma + 1e-9)
        candle_vol = vol_base * (0.4 + 0.5 * move + rnd.random() * 0.4)
        candles.append(
            {
                "t": now,
                "o": round(o, 6),
                "h": round(hi, 6),
                "l": round(lo, 6),
                "c": round(c, 6),
                "v": round(candle_vol, 2),
            }
        )
        price = c
        now += TF_MIN["5m"] * 60_000
    return candles


def resample(candles: List[dict], factor: int) -> List[dict]:
    out: List[dict] = []
    for i in range(0, len(candles) - factor + 1, factor):
        grp = candles[i : i + factor]
        out.append(
            {
                "t": grp[0]["t"],
                "o": grp[0]["o"],
                "h": max(c["h"] for c in grp),
                "l": min(c["l"] for c in grp),
                "c": grp[-1]["c"],
                "v": sum(c["v"] for c in grp),
            }
        )
    return out


def build_mtf(
    symbol: str,
    regime: Optional[str] = None,
    count_5m: int = 2400,
    start_price: float = 100.0,
    start_ms: Optional[int] = None,
) -> Dict[str, List[dict]]:
    """Return a dict with keys '5m','15m','1h','4h' of consistent candles."""
    if regime is None:
        regime = regime_from_symbol(symbol)
    if start_ms is None:
        # Fixed epoch so reloads are deterministic.
        start_ms = 1_700_000_000_000
    seed = abs(hash(f"{symbol}:{regime}")) % (2**31)
    base = _base_5m(count_5m, regime, seed, start_price, start_ms)
    return {
        "5m": base,
        "15m": resample(base, 3),
        "1h": resample(base, 12),
        "4h": resample(base, 48),
    }


def generate(tf: str, count: int, regime: str = "range", seed: int = 1, start_price: float = 100.0) -> List[dict]:
    """Generate a single timeframe series (standalone helper for tests/charts)."""
    if tf == "5m":
        return _base_5m(count, regime, seed, start_price, 1_700_000_000_000)
    base = _base_5m(count * 48, regime, seed, start_price, 1_700_000_000_000)
    factor = {"15m": 3, "1h": 12, "4h": 48}.get(tf, 3)
    return resample(base, factor)[-count:]


def last_price(symbol: str, regime: Optional[str] = None) -> float:
    mtf = build_mtf(symbol, regime, count_5m=240)
    return mtf["5m"][-1]["c"]
